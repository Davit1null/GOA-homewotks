import shutil
import tempfile

from django.test import TestCase, override_settings
from django.urls import reverse

from users.models import User
from users.tests import make_image
from .models import Comment, Product

TEST_MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=TEST_MEDIA)
class ProductTestCase(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEST_MEDIA, ignore_errors=True)

    def setUp(self):
        self.owner = User.objects.create_user('owner', 'owner@gmail.com', 'Str0ngPass!x')
        self.other = User.objects.create_user('other', 'other@gmail.com', 'Str0ngPass!x')
        self.product = Product.objects.create(title='Lamp', price=9.5, desc='nice', rating=4, user=self.owner)

    def as_user(self, username):
        self.client.login(username=username, password='Str0ngPass!x')

    def valid_data(self, **overrides):
        data = {'title': 'Chair', 'price': '20', 'desc': 'wooden', 'rating': '5'}
        data.update(overrides)
        return data


class ProductPagesTests(ProductTestCase):
    def test_list_and_detail_work(self):
        self.assertContains(self.client.get(reverse('all_products')), 'Lamp')
        r = self.client.get(reverse('product_detail', args=[self.product.id]))
        self.assertContains(r, 'Lamp')
        self.assertEqual(r.context['product_holder'], self.owner)  # the owner, not user-with-the-product's-id

    def test_unknown_product_is_404(self):
        self.assertEqual(self.client.get(reverse('product_detail', args=[9999])).status_code, 404)


class AddProductTests(ProductTestCase):
    def test_add_requires_login(self):
        r = self.client.post(reverse('add_product'), self.valid_data())
        self.assertEqual(r.status_code, 302)
        self.assertIn(reverse('user_login'), r.url)
        self.assertEqual(Product.objects.count(), 1)

    def test_add_product_sets_owner_and_uploads_image(self):
        self.as_user('other')
        r = self.client.post(reverse('add_product'), {**self.valid_data(), 'image': make_image()})
        self.assertRedirects(r, reverse('all_products'))
        created = Product.objects.get(title='Chair')
        self.assertEqual(created.user, self.other)
        self.assertTrue(created.image.name.startswith('products/'))

    def test_add_validations(self):
        self.as_user('other')
        bad = {
            'rating 0': {'rating': '0'}, 'rating 6': {'rating': '6'},
            'price 0': {'price': '0'}, 'negative price': {'price': '-3'},
            'short title': {'title': 'ab'}, 'blank title': {'title': '   '},
        }
        for label, override in bad.items():
            with self.subTest(label):
                r = self.client.post(reverse('add_product'), self.valid_data(**override))
                self.assertEqual(r.status_code, 200)
                self.assertTrue(r.context['product_add_form'].errors)
        self.assertEqual(Product.objects.count(), 1)


class DeleteProductTests(ProductTestCase):
    def url(self):
        return reverse('delete_product', args=[self.product.id])

    def test_owner_can_delete(self):
        self.as_user('owner')
        self.assertRedirects(self.client.post(self.url()), reverse('all_products'))
        self.assertFalse(Product.objects.filter(pk=self.product.pk).exists())

    def test_other_user_cannot_delete(self):
        self.as_user('other')
        self.assertEqual(self.client.post(self.url()).status_code, 403)
        self.assertTrue(Product.objects.filter(pk=self.product.pk).exists())

    def test_anonymous_cannot_delete(self):
        self.assertEqual(self.client.post(self.url()).status_code, 302)
        self.assertTrue(Product.objects.filter(pk=self.product.pk).exists())

    def test_get_request_never_deletes(self):
        self.as_user('owner')
        self.assertEqual(self.client.get(self.url()).status_code, 405)
        self.assertTrue(Product.objects.filter(pk=self.product.pk).exists())

    def test_delete_button_is_only_shown_to_the_owner(self):
        detail = reverse('product_detail', args=[self.product.id])
        self.as_user('other')
        self.assertNotContains(self.client.get(detail), self.url())
        self.as_user('owner')
        self.assertContains(self.client.get(detail), self.url())


class LikeCommentTests(ProductTestCase):
    def test_like_toggles(self):
        self.as_user('other')
        url = reverse('like_product', args=[self.product.id])
        self.client.post(url)
        self.assertEqual(self.product.likes.count(), 1)
        self.assertContains(self.client.get(reverse('product_detail', args=[self.product.id])), 'unlike')
        self.client.post(url)
        self.assertEqual(self.product.likes.count(), 0)

    def test_one_user_counts_once_many_users_add_up(self):
        self.as_user('other')
        self.client.post(reverse('like_product', args=[self.product.id]))
        self.client.logout()
        self.as_user('owner')
        self.client.post(reverse('like_product', args=[self.product.id]))
        self.assertEqual(self.product.likes.count(), 2)

    def test_like_requires_login_and_post(self):
        url = reverse('like_product', args=[self.product.id])
        self.assertEqual(self.client.post(url).status_code, 302)
        self.assertEqual(self.product.likes.count(), 0)
        self.as_user('other')
        self.assertEqual(self.client.get(url).status_code, 405)

    def test_comment(self):
        self.as_user('other')
        url = reverse('add_comment', args=[self.product.id])
        self.assertRedirects(self.client.post(url, {'text': 'great lamp'}),
                             reverse('product_detail', args=[self.product.id]))
        comment = Comment.objects.get()
        self.assertEqual((comment.user, comment.product, comment.text), (self.other, self.product, 'great lamp'))
        self.assertContains(self.client.get(reverse('product_detail', args=[self.product.id])), 'great lamp')

    def test_empty_comment_rejected_and_anonymous_blocked(self):
        url = reverse('add_comment', args=[self.product.id])
        self.assertEqual(self.client.post(url, {'text': 'hi'}).status_code, 302)  # anonymous -> login
        self.as_user('other')
        self.assertEqual(self.client.post(url, {'text': '   '}).status_code, 400)
        self.assertEqual(Comment.objects.count(), 0)

    def test_deleting_a_product_removes_its_comments(self):
        Comment.objects.create(product=self.product, user=self.other, text='x')
        self.product.delete()
        self.assertEqual(Comment.objects.count(), 0)
