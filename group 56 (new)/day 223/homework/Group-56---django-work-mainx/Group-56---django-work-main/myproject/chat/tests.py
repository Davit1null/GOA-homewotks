from django.test import TestCase
from django.urls import reverse

from users.models import User
from .models import ChatMessage


class GlobalChatTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user('alice', 'a@gmail.com', 'Str0ngPass!x')
        self.bob = User.objects.create_user('bob', 'b@gmail.com', 'Str0ngPass!x')

    def test_chat_requires_login(self):
        for name in ('chat_room', 'chat_messages'):
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 302)
            self.assertIn(reverse('user_login'), r.url)
        self.assertEqual(self.client.post(reverse('chat_room'), {'text': 'hi'}).status_code, 302)
        self.assertEqual(ChatMessage.objects.count(), 0)

    def test_send_and_everyone_sees_it(self):
        self.client.login(username='alice', password='Str0ngPass!x')
        self.assertRedirects(self.client.post(reverse('chat_room'), {'text': 'hello world'}), reverse('chat_room'))
        self.client.logout()
        self.client.login(username='bob', password='Str0ngPass!x')
        r = self.client.get(reverse('chat_room'))
        self.assertContains(r, 'hello world')
        self.assertContains(r, 'alice')

    def test_empty_message_rejected(self):
        self.client.login(username='alice', password='Str0ngPass!x')
        r = self.client.post(reverse('chat_room'), {'text': '   '})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(ChatMessage.objects.count(), 0)

    def test_polling_endpoint_returns_only_newer_messages(self):
        first = ChatMessage.objects.create(user=self.alice, text='one')
        ChatMessage.objects.create(user=self.bob, text='two')
        self.client.login(username='bob', password='Str0ngPass!x')
        data = self.client.get(reverse('chat_messages'), {'after': first.id}).json()
        self.assertEqual([m['text'] for m in data['messages']], ['two'])
        self.assertEqual(data['messages'][0]['user'], 'bob')
        self.assertEqual(len(self.client.get(reverse('chat_messages')).json()['messages']), 2)
        self.assertEqual(self.client.get(reverse('chat_messages'), {'after': 'junk'}).status_code, 200)

    def test_message_html_is_escaped_in_page(self):
        ChatMessage.objects.create(user=self.alice, text='<script>alert(1)</script>')
        self.client.login(username='bob', password='Str0ngPass!x')
        self.assertNotContains(self.client.get(reverse('chat_room')), '<script>alert(1)</script>')
