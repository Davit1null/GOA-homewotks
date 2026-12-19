import shutil
import tempfile

from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from .models import User
from .tests import make_image
from .verification import MAX_ATTEMPTS

TEST_MEDIA = tempfile.mkdtemp()
PASSWORD = 'Str0ngPass!x'


def code_from_mail():
    return mail.outbox[-1].body.split('code is ')[1].strip()


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend', MEDIA_ROOT=TEST_MEDIA)
class ApiTestCase(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEST_MEDIA, ignore_errors=True)

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = User.objects.create_user('alice', 'alice@gmail.com', PASSWORD,
                                             first_name='Alice', last_name='Smith')

    def login(self, username='alice'):
        self.assertTrue(self.client.login(username=username, password=PASSWORD))


class RegistrationApiTests(ApiTestCase):
    def payload(self, **overrides):
        data = {'first_name': 'New', 'last_name': 'User', 'username': 'newbie',
                'email': 'newbie@gmail.com', 'password': 'Another$tr0ng1'}
        data.update(overrides)
        return data

    def test_register_then_login(self):
        r = self.client.post('/api/users/', self.payload(), format='json')
        self.assertEqual(r.status_code, 201)
        self.assertNotIn('password', r.data)
        user = User.objects.get(username='newbie')
        self.assertNotEqual(user.password, 'Another$tr0ng1')  # stored hashed
        self.assertTrue(user.check_password('Another$tr0ng1'))
        r = self.client.post('/api/login/', {'username': 'newbie', 'password': 'Another$tr0ng1'}, format='json')
        self.assertEqual(r.status_code, 200)

    def test_rejections(self):
        cases = {
            'weak password': ({'password': '123'}, 'password'),
            'common password': ({'password': 'password123'}, 'password'),
            'password like username': ({'username': 'newbie', 'password': 'newbie123'}, 'password'),
            'duplicate username': ({'username': 'alice'}, 'username'),
            'duplicate email (any case)': ({'email': 'ALICE@gmail.com'}, 'email'),
            'bad email': ({'email': 'nope'}, 'email'),
            'missing email': ({'email': None}, 'email'),
        }
        for label, (override, field) in cases.items():
            with self.subTest(label):
                data = self.payload(**override)
                data = {k: v for k, v in data.items() if v is not None}
                r = self.client.post('/api/users/', data, format='json')
                self.assertEqual(r.status_code, 400)
                self.assertIn(field, r.data)
        self.assertEqual(User.objects.count(), 1)

    def test_users_cannot_be_listed(self):
        self.login()
        self.assertEqual(self.client.get('/api/users/').status_code, 405)


class LoginLogoutApiTests(ApiTestCase):
    def test_login_success(self):
        r = self.client.post('/api/login/', {'username': 'alice', 'password': PASSWORD}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['username'], 'alice')
        self.assertNotIn('password', r.data)
        self.assertEqual(self.client.get('/api/users/me/').data['id'], self.user.id)  # session works

    def test_login_failure(self):
        r = self.client.post('/api/login/', {'username': 'alice', 'password': 'wrong'}, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.data, {'error': "Couldn't find user"})
        self.assertIsNone(self.client.get('/api/users/me/').data['id'])

    def test_login_with_missing_fields(self):
        self.assertEqual(self.client.post('/api/login/', {'username': 'alice'}, format='json').status_code, 400)

    def test_inactive_user_cannot_login(self):
        User.objects.filter(pk=self.user.pk).update(is_active=False)
        r = self.client.post('/api/login/', {'username': 'alice', 'password': PASSWORD}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_logout(self):
        self.login()
        r = self.client.post('/api/logout/')
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(self.client.get('/api/users/me/').data['id'])
        self.assertEqual(self.client.get('/api/tasks/').status_code, 403)


class CsrfFlowLikeTheReactAppTests(ApiTestCase):
    """The React app sends the csrftoken cookie back as an X-CSRFToken header (axios settings)."""

    def test_full_browser_like_flow_with_csrf_enforced(self):
        client = APIClient(enforce_csrf_checks=True)

        # 1) app start: /me/ must hand out the csrftoken cookie, even for an anonymous visitor
        r = client.get('/api/users/me/')
        self.assertEqual(r.data, {'id': None, 'username': ''})
        self.assertIn('csrftoken', r.cookies)

        # 2) logging in does not need a csrf header (nobody is authenticated yet) and rotates the token
        r = client.post('/api/login/', {'username': 'alice', 'password': PASSWORD}, format='json')
        self.assertEqual(r.status_code, 200)
        token = client.cookies['csrftoken'].value

        # 3) authenticated unsafe requests need the header
        self.assertEqual(client.post('/api/tasks/', {'title': 'x'}, format='json').status_code, 403)
        r = client.post('/api/tasks/', {'title': 'x'}, format='json', HTTP_X_CSRFTOKEN=token)
        self.assertEqual(r.status_code, 201)

        # 4) ... including logout
        self.assertEqual(client.post('/api/logout/').status_code, 403)
        self.assertEqual(client.post('/api/logout/', HTTP_X_CSRFTOKEN=token).status_code, 200)

    def test_cors_preflight_from_the_react_dev_server(self):
        for origin in ('http://localhost:5173', 'http://127.0.0.1:5173'):
            with self.subTest(origin):
                r = self.client.options('/api/tasks/', HTTP_ORIGIN=origin,
                                        HTTP_ACCESS_CONTROL_REQUEST_METHOD='POST',
                                        HTTP_ACCESS_CONTROL_REQUEST_HEADERS='content-type,x-csrftoken')
                self.assertEqual(r['Access-Control-Allow-Origin'], origin)
                self.assertEqual(r['Access-Control-Allow-Credentials'], 'true')
                self.assertIn('x-csrftoken', r['Access-Control-Allow-Headers'])

    def test_unknown_origin_gets_no_cors_headers(self):
        r = self.client.get('/api/users/me/', HTTP_ORIGIN='https://evil.example')
        self.assertNotIn('Access-Control-Allow-Origin', r)


class MeApiTests(ApiTestCase):
    def test_anonymous_me(self):
        r = self.client.get('/api/users/me/')
        self.assertEqual((r.status_code, r.data), (200, {'id': None, 'username': ''}))

    def test_authenticated_me(self):
        self.login()
        data = self.client.get('/api/users/me/').data
        self.assertEqual(data['username'], 'alice')
        self.assertEqual(data['first_name'], 'Alice')
        self.assertNotIn('password', data)

    def test_patch_profile_json(self):
        self.login()
        r = self.client.patch('/api/users/me/', {'first_name': 'Alicia', 'email': 'alicia@gmail.com'}, format='json')
        self.assertEqual(r.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual((self.user.first_name, self.user.email), ('Alicia', 'alicia@gmail.com'))

    def test_patch_profile_picture_multipart(self):
        self.login()
        r = self.client.patch('/api/users/me/', {'first_name': 'Alice', 'profile_picture': make_image()},
                              format='multipart')
        self.assertEqual(r.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.profile_picture.name.startswith('profiles/'))
        self.assertTrue(r.data['profile_picture'].startswith('http'))  # absolute url the <img> can use

    def test_patch_rejects_non_image(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        self.login()
        fake = SimpleUploadedFile('x.png', b'not an image', content_type='image/png')
        r = self.client.patch('/api/users/me/', {'profile_picture': fake}, format='multipart')
        self.assertEqual(r.status_code, 400)

    def test_patch_cannot_overwrite_the_password_with_plain_text(self):
        self.login()
        self.client.patch('/api/users/me/', {'password': 'hacked-plain'}, format='json')
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PASSWORD))
        self.assertNotEqual(self.user.password, 'hacked-plain')

    def test_patch_validation_errors_are_reported(self):
        User.objects.create_user('bob', 'bob@gmail.com', PASSWORD)
        self.login()
        r = self.client.patch('/api/users/me/', {'username': 'bob'}, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('username', r.data)
        r = self.client.patch('/api/users/me/', {'email': 'BOB@gmail.com'}, format='json')
        self.assertEqual(r.status_code, 400)
        r = self.client.patch('/api/users/me/', {'email': 'alice@gmail.com'}, format='json')  # keeping your own is fine
        self.assertEqual(r.status_code, 200)

    def test_patch_anonymous_is_rejected(self):
        self.assertEqual(self.client.patch('/api/users/me/', {'first_name': 'x'}, format='json').status_code, 403)


class ChangePasswordApiTests(ApiTestCase):
    URL = '/api/users/change-password/'

    def test_requires_login(self):
        r = self.client.post(self.URL, {'old_password': PASSWORD, 'new_password': 'NewStr0ng!pw9'}, format='json')
        self.assertEqual(r.status_code, 403)

    def test_success_keeps_the_session(self):
        self.login()
        r = self.client.post(self.URL, {'old_password': PASSWORD, 'new_password': 'NewStr0ng!pw9'}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.client.get('/api/users/me/').data['id'], self.user.id)  # still logged in
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('NewStr0ng!pw9'))

    def test_wrong_old_password(self):
        self.login()
        r = self.client.post(self.URL, {'old_password': 'nope', 'new_password': 'NewStr0ng!pw9'}, format='json')
        self.assertEqual(r.status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PASSWORD))

    def test_weak_new_password(self):
        self.login()
        r = self.client.post(self.URL, {'old_password': PASSWORD, 'new_password': '123'}, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('message', r.data)


class ForgotPasswordApiTests(ApiTestCase):
    FORGOT = '/api/users/forgot-password/'
    RESET = '/api/users/reset-password/'

    def test_full_flow_for_a_logged_out_user(self):
        r = self.client.post(self.FORGOT, {'email': 'alice@gmail.com'}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['alice@gmail.com'])
        code = code_from_mail()
        self.assertTrue(code.isdigit() and len(code) == 6)

        r = self.client.post(self.RESET, {'user_verification_code': code, 'new_password': 'Brand$New77x'}, format='json')
        self.assertEqual(r.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('Brand$New77x'))
        self.assertEqual(self.client.get('/api/users/me/').data['id'], self.user.id)  # logged in afterwards

        # the code works exactly once
        r = self.client.post(self.RESET, {'user_verification_code': code, 'new_password': 'Other$New77x'}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_email_lookup_ignores_case(self):
        self.client.post(self.FORGOT, {'email': 'ALICE@Gmail.com'}, format='json')
        self.assertEqual(len(mail.outbox), 1)

    def test_unknown_email_gets_the_same_answer_and_no_mail(self):
        known = self.client.post(self.FORGOT, {'email': 'alice@gmail.com'}, format='json')
        unknown = self.client.post(self.FORGOT, {'email': 'ghost@gmail.com'}, format='json')
        self.assertEqual((unknown.status_code, unknown.data), (known.status_code, known.data))
        self.assertEqual(len(mail.outbox), 1)  # only the real account got an email

    def test_wrong_code(self):
        self.client.post(self.FORGOT, {'email': 'alice@gmail.com'}, format='json')
        r = self.client.post(self.RESET, {'user_verification_code': '000000', 'new_password': 'Brand$New77x'}, format='json')
        self.assertEqual((r.status_code, r.data['message']), (400, 'Invalid Verification Code'))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PASSWORD))

    def test_brute_forcing_the_code_is_stopped(self):
        self.client.post(self.FORGOT, {'email': 'alice@gmail.com'}, format='json')
        good = code_from_mail()
        for _ in range(MAX_ATTEMPTS):
            self.client.post(self.RESET, {'user_verification_code': 'x', 'new_password': 'Brand$New77x'}, format='json')
        r = self.client.post(self.RESET, {'user_verification_code': good, 'new_password': 'Brand$New77x'}, format='json')
        self.assertEqual(r.status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PASSWORD))

    def test_reset_without_asking_for_a_code_first(self):
        r = self.client.post(self.RESET, {'user_verification_code': '123456', 'new_password': 'Brand$New77x'}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_weak_new_password_keeps_the_code_usable(self):
        self.client.post(self.FORGOT, {'email': 'alice@gmail.com'}, format='json')
        code = code_from_mail()
        r = self.client.post(self.RESET, {'user_verification_code': code, 'new_password': '123'}, format='json')
        self.assertEqual(r.status_code, 400)
        r = self.client.post(self.RESET, {'user_verification_code': code, 'new_password': 'Brand$New77x'}, format='json')
        self.assertEqual(r.status_code, 200)

    def test_code_for_one_browser_session_does_not_work_in_another(self):
        self.client.post(self.FORGOT, {'email': 'alice@gmail.com'}, format='json')
        code = code_from_mail()
        attacker = APIClient()
        r = attacker.post(self.RESET, {'user_verification_code': code, 'new_password': 'Brand$New77x'}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_inactive_and_shared_emails_get_no_mail(self):
        User.objects.create_user('twin', 'alice@gmail.com', PASSWORD)  # now two accounts share the email
        self.client.post(self.FORGOT, {'email': 'alice@gmail.com'}, format='json')
        self.assertEqual(len(mail.outbox), 0)

    def test_email_is_required(self):
        self.assertEqual(self.client.post(self.FORGOT, {}, format='json').status_code, 400)
