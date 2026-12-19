from django.test import TestCase
from django.urls import reverse

from .models import Review


class MainPagesTests(TestCase):
    def test_static_pages_load(self):
        for name in ('main_page', 'about_page', 'contact_page', 'services_page'):
            with self.subTest(name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_add_review_works(self):
        # used to crash with: AttributeError: 'QueryDict' object has no attribute 'POST'
        r = self.client.post(reverse('services_page'), {'title': 'Great', 'desc': 'loved it', 'rating': '5'})
        self.assertRedirects(r, reverse('main_page'))
        self.assertEqual(Review.objects.get().title, 'Great')
        self.assertContains(self.client.get(reverse('main_page')), 'loved it')

    def test_review_rating_must_be_1_to_5(self):
        for rating in ('0', '6', ''):
            r = self.client.post(reverse('services_page'), {'title': 'x', 'desc': 'y', 'rating': rating})
            self.assertEqual(r.status_code, 200)
        self.assertEqual(Review.objects.count(), 0)

    def test_nav_changes_with_login_state(self):
        from users.models import User
        self.assertContains(self.client.get(reverse('main_page')), reverse('user_login'))
        User.objects.create_user('bob', 'bob@gmail.com', 'Str0ngPass!x')
        self.client.login(username='bob', password='Str0ngPass!x')
        r = self.client.get(reverse('main_page'))
        self.assertContains(r, 'profile (bob)')
        self.assertNotContains(r, reverse('add_user'))
