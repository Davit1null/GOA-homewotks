from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from users.models import User
from .models import Task

TASKS = '/api/tasks/'


class TaskApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.alice = User.objects.create_user('alice', 'a@gmail.com', 'Str0ngPass!x')
        self.bob = User.objects.create_user('bob', 'b@gmail.com', 'Str0ngPass!x')
        self.client = APIClient()

    def login(self, username):
        self.client.login(username=username, password='Str0ngPass!x')

    def test_anonymous_gets_403(self):
        self.assertEqual(self.client.get(TASKS).status_code, 403)
        self.assertEqual(self.client.post(TASKS, {'title': 'x'}, format='json').status_code, 403)

    def test_create_assigns_the_logged_in_user_as_owner(self):
        self.login('alice')
        r = self.client.post(TASKS, {'title': 'buy milk'}, format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data['title'], 'buy milk')
        self.assertEqual(r.data['task_owner'], self.alice.id)
        self.assertEqual(Task.objects.get().task_owner, self.alice)

    def test_owner_cannot_be_forged_through_the_request_body(self):
        self.login('alice')
        r = self.client.post(TASKS, {'title': 'x', 'task_owner': self.bob.id}, format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(Task.objects.get().task_owner, self.alice)

    def test_blank_title_is_rejected(self):
        self.login('alice')
        self.assertEqual(self.client.post(TASKS, {'title': '   '}, format='json').status_code, 400)

    def test_each_user_only_sees_their_own_tasks(self):
        Task.objects.create(title='alice task', task_owner=self.alice)
        Task.objects.create(title='bob task', task_owner=self.bob)
        self.login('alice')
        self.assertEqual([t['title'] for t in self.client.get(TASKS).json()], ['alice task'])
        self.client.logout()
        self.login('bob')
        self.assertEqual([t['title'] for t in self.client.get(TASKS).json()], ['bob task'])

    def test_edit_and_delete_own_task(self):
        task = Task.objects.create(title='old', task_owner=self.alice)
        self.login('alice')
        r = self.client.patch(f'{TASKS}{task.id}/', {'title': 'new'}, format='json')
        self.assertEqual((r.status_code, r.data['title']), (200, 'new'))
        self.assertEqual(self.client.delete(f'{TASKS}{task.id}/').status_code, 204)
        self.assertFalse(Task.objects.exists())

    def test_cannot_touch_someone_elses_task(self):
        task = Task.objects.create(title='bob task', task_owner=self.bob)
        self.login('alice')
        self.assertEqual(self.client.get(f'{TASKS}{task.id}/').status_code, 404)
        self.assertEqual(self.client.patch(f'{TASKS}{task.id}/', {'title': 'hacked'}, format='json').status_code, 404)
        self.assertEqual(self.client.delete(f'{TASKS}{task.id}/').status_code, 404)
        task.refresh_from_db()
        self.assertEqual(task.title, 'bob task')

    def test_deleting_a_user_deletes_their_tasks(self):
        Task.objects.create(title='x', task_owner=self.alice)
        self.alice.delete()
        self.assertEqual(Task.objects.count(), 0)
