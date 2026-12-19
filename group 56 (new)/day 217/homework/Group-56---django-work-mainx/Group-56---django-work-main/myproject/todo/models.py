from django.conf import settings
from django.db import models


# Levels 213-216, 220: the Todo App's task. Every task belongs to exactly one user (task_owner).
class Task(models.Model):
    title = models.TextField()
    task_owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='tasks',
    )

    def __str__(self):
        return self.title[:50]
