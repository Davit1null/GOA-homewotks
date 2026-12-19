from django.test import TestCase
from django.urls import reverse

from users.models import User


class AdminSmokeTests(TestCase):
    """Every model is registered in the admin panel - make sure all of those pages render."""

    def setUp(self):
        User.objects.create_superuser('boss', 'boss@gmail.com', 'Str0ngPass!x')
        self.client.login(username='boss', password='Str0ngPass!x')

    def test_admin_pages_render(self):
        for model in ('users.user', 'products.product', 'products.comment',
                      'chat.chatmessage', 'todo.task', 'main.review'):
            app, name = model.split('.')
            for view in ('changelist', 'add'):
                with self.subTest(model=model, view=view):
                    r = self.client.get(reverse(f'admin:{app}_{name}_{view}'))
                    self.assertEqual(r.status_code, 200)

    def test_user_created_in_admin_can_log_in(self):
        # with a bare admin.site.register(User) the typed password was stored as readable text
        r = self.client.post(reverse('admin:users_user_add'), {
            'username': 'madeinadmin', 'password1': 'Adm1n$Created9', 'password2': 'Adm1n$Created9',
            'usable_password': 'true',
        })
        self.assertEqual(r.status_code, 302, getattr(r, 'context', None) and r.context['adminform'].form.errors)
        self.client.logout()
        self.assertTrue(self.client.login(username='madeinadmin', password='Adm1n$Created9'))
