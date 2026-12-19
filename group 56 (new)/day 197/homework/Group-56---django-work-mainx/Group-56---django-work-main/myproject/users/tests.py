import io
import shutil
import tempfile
import time
from unittest import mock

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from .models import User
from .verification import MAX_ATTEMPTS

TEST_MEDIA = tempfile.mkdtemp()


def make_image(name='pic.png', size=(10, 10)):
    buffer = io.BytesIO()
    Image.new('RGB', size, 'red').save(buffer, 'PNG')
    return SimpleUploadedFile(name, buffer.getvalue(), content_type='image/png')


def valid_registration(**overrides):
    data = {
        'username': 'alice', 'first_name': 'Alice', 'last_name': 'Smith',
        'email': 'alice@gmail.com', 'age': '25',
        'password1': 'Str0ngPass!x', 'password2': 'Str0ngPass!x',
    }
    data.update(overrides)
    return data


def code_from_mail():
    return mail.outbox[-1].body.split('code is ')[1].strip()


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend', MEDIA_ROOT=TEST_MEDIA)
class UsersTestCase(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEST_MEDIA, ignore_errors=True)

    def make_user(self, username='bob', password='Str0ngPass!x', **kwargs):
        return User.objects.create_user(username=username, password=password,
                                        email=kwargs.pop('email', f'{username}@gmail.com'), **kwargs)


class RegistrationTests(UsersTestCase):
    def test_pages_load(self):
        for name in ('add_user', 'user_login', 'main_users'):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_full_flow_register_verify_login(self):
        r = self.client.post(reverse('add_user'), valid_registration())
        self.assertRedirects(r, reverse('verification'))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['alice@gmail.com'])
        self.assertFalse(User.objects.filter(username='alice').exists())  # not created before verification

        # the raw password must never sit in the session
        stored = str(dict(self.client.session))
        self.assertNotIn('Str0ngPass!x', stored)

        r = self.client.post(reverse('verification'), {'user_verification_input': code_from_mail()})
        self.assertRedirects(r, reverse('user_login'))

        user = User.objects.get(username='alice')
        self.assertEqual((user.email, user.age, user.first_name), ('alice@gmail.com', 25, 'Alice'))
        self.assertNotEqual(user.password, 'Str0ngPass!x')  # hashed
        self.assertTrue(user.check_password('Str0ngPass!x'))
        self.assertTrue(self.client.login(username='alice', password='Str0ngPass!x'))

    def test_wrong_code_does_not_create_user(self):
        self.client.post(reverse('add_user'), valid_registration())
        r = self.client.post(reverse('verification'), {'user_verification_input': 'nope00'})
        self.assertContains(r, 'incorrect code')
        self.assertFalse(User.objects.filter(username='alice').exists())

    def test_too_many_wrong_codes_locks_the_challenge(self):
        self.client.post(reverse('add_user'), valid_registration())
        good = code_from_mail()
        for _ in range(MAX_ATTEMPTS):
            self.client.post(reverse('verification'), {'user_verification_input': 'wrong1'})
        r = self.client.post(reverse('verification'), {'user_verification_input': good})
        self.assertFalse(User.objects.filter(username='alice').exists())
        self.assertRedirects(r, reverse('add_user'))  # challenge is gone -> back to the start

    def test_expired_code_is_rejected(self):
        self.client.post(reverse('add_user'), valid_registration())
        good = code_from_mail()
        with mock.patch('users.verification.time.time', return_value=time.time() + 3600):  # one hour later
            r = self.client.post(reverse('verification'), {'user_verification_input': good})
        self.assertFalse(User.objects.filter(username='alice').exists())
        self.assertContains(r, 'expired')

    def test_verification_page_without_registration_redirects(self):
        self.assertRedirects(self.client.get(reverse('verification')), reverse('add_user'))

    def test_validation_rules(self):
        self.make_user('taken', email='taken@gmail.com')
        cases = {
            'username with digits': {'username': 'alice1'},
            'username with symbol': {'username': 'ali$ce'},
            'non gmail email': {'email': 'alice@yahoo.com'},
            'email already used': {'email': 'taken@gmail.com'},
            'username already used': {'username': 'taken'},
            'password without number': {'password1': 'OnlyLetters!!', 'password2': 'OnlyLetters!!'},
            'password too short': {'password1': 'ab1', 'password2': 'ab1'},
            'passwords differ': {'password2': 'Different1Pass!'},
            'age out of range': {'age': '0'},
        }
        for label, override in cases.items():
            with self.subTest(label):
                r = self.client.post(reverse('add_user'), valid_registration(**override))
                self.assertEqual(r.status_code, 200)
                self.assertTrue(r.context['register_form'].errors)
                self.assertEqual(len(mail.outbox), 0)

    def test_logged_in_user_is_sent_away_from_registration(self):
        self.make_user()
        self.client.login(username='bob', password='Str0ngPass!x')
        self.assertRedirects(self.client.get(reverse('add_user')), reverse('user_profile'))


class LoginProfileTests(UsersTestCase):
    def setUp(self):
        self.user = self.make_user('bob', age=30)

    def login(self):
        self.client.login(username='bob', password='Str0ngPass!x')

    def test_login_success_redirects_to_profile(self):
        r = self.client.post(reverse('user_login'), {'username': 'bob', 'password': 'Str0ngPass!x'})
        self.assertRedirects(r, reverse('user_profile'))
        self.assertIn('_auth_user_id', self.client.session)

    def test_login_failure_shows_error_and_stays_anonymous(self):
        r = self.client.post(reverse('user_login'), {'username': 'bob', 'password': 'wrong'})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.context['login_form'].errors)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_login_next_is_followed_but_only_for_local_urls(self):
        url = reverse('user_login')
        creds = {'username': 'bob', 'password': 'Str0ngPass!x'}
        r = self.client.post(url, {**creds, 'next': reverse('add_product')})
        self.assertRedirects(r, reverse('add_product'))
        self.client.logout()
        r = self.client.post(url, {**creds, 'next': 'https://evil.example/'})
        self.assertRedirects(r, reverse('user_profile'))

    def test_logout_requires_post(self):
        self.login()
        self.assertEqual(self.client.get(reverse('logout_user')).status_code, 405)
        self.assertIn('_auth_user_id', self.client.session)
        self.assertRedirects(self.client.post(reverse('logout_user')), reverse('main_users'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_profile_and_edit_need_login(self):
        for name in ('user_profile', 'edit_user', 'password_change'):
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 302)
            self.assertIn(reverse('user_login'), r.url)

    def test_profile_page(self):
        self.login()
        r = self.client.get(reverse('user_profile'))
        self.assertContains(r, 'bob@gmail.com')

    def test_edit_profile_and_upload_picture(self):
        self.login()
        r = self.client.post(reverse('edit_user'), {
            'username': 'bobby', 'first_name': 'Bob', 'last_name': 'B',
            'email': 'bobby@gmail.com', 'age': '31', 'profile_picture': make_image(),
        })
        self.assertRedirects(r, reverse('user_profile'))
        self.user.refresh_from_db()
        self.assertEqual((self.user.username, self.user.age, self.user.email), ('bobby', 31, 'bobby@gmail.com'))
        self.assertTrue(self.user.profile_picture.name.startswith('profiles/'))
        self.assertContains(self.client.get(reverse('user_profile')), self.user.profile_picture.url)

    def test_edit_rejects_duplicate_username_and_non_image(self):
        self.make_user('carol')
        self.login()
        r = self.client.post(reverse('edit_user'), {'username': 'carol', 'email': 'bob@gmail.com'})
        self.assertEqual(r.status_code, 200)
        self.assertIn('username', r.context['profile_edit_form'].errors)
        fake = SimpleUploadedFile('x.png', b'not an image', content_type='image/png')
        r = self.client.post(reverse('edit_user'), {'username': 'bob', 'email': 'bob@gmail.com', 'profile_picture': fake})
        self.assertIn('profile_picture', r.context['profile_edit_form'].errors)
        # a failed edit must not leak into the logged in user shown in the page
        self.assertEqual(r.context['user'].username, 'bob')

    def test_edit_keeps_old_accounts_editable(self):
        old = self.make_user('old99', age=40, email='old@yahoo.com')  # breaks the registration rules
        self.client.login(username='old99', password='Str0ngPass!x')
        r = self.client.post(reverse('edit_user'), {'username': 'old99', 'email': 'old@yahoo.com', 'age': '41'})
        self.assertRedirects(r, reverse('user_profile'))
        old.refresh_from_db()
        self.assertEqual(old.age, 41)

    def test_change_password_keeps_user_logged_in(self):
        self.login()
        r = self.client.post(reverse('password_change'), {
            'old_password': 'Str0ngPass!x', 'new_password1': 'NewStr0ng!pw9', 'new_password2': 'NewStr0ng!pw9'})
        self.assertRedirects(r, reverse('user_profile'))
        self.assertEqual(self.client.get(reverse('user_profile')).status_code, 200)  # still logged in
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('NewStr0ng!pw9'))

    def test_change_password_wrong_old_password(self):
        self.login()
        r = self.client.post(reverse('password_change'), {
            'old_password': 'nope', 'new_password1': 'NewStr0ng!pw9', 'new_password2': 'NewStr0ng!pw9'})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.context['password_change_form'].errors)


class UserPagesTests(UsersTestCase):
    def test_user_page_works_and_leaks_nothing(self):
        user = self.make_user('bob', age=30)
        r = self.client.get(reverse('user_info', args=[user.id]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'bob')
        self.assertNotContains(r, 'pbkdf2')       # no password hash
        self.assertNotContains(r, 'bob@gmail.com')  # no email of other users

    def test_unknown_user_is_404_not_500(self):
        self.assertEqual(self.client.get(reverse('user_info', args=[9999])).status_code, 404)

    def test_user_list(self):
        self.make_user('bob')
        self.assertContains(self.client.get(reverse('main_users')), 'bob')
