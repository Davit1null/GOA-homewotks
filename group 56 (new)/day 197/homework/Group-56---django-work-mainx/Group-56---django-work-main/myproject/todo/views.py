from rest_framework.permissions import IsAuthenticated
from rest_framework.viewsets import ModelViewSet

from .models import Task
from .serializers import TaskSerializer


# ModelViewSet -> class based view with the request -> action mapping already written:
# GET /tasks/ -> list, GET /tasks/id/ -> one task, POST /tasks/ -> create,
# PUT/PATCH /tasks/id/ -> change, DELETE /tasks/id/ -> remove
class TaskViewSet(ModelViewSet):
    serializer_class = TaskSerializer
    permission_classes = [IsAuthenticated]  # anonymous requests get 403

    # Level 220: every user only sees (and can only edit / delete) their own tasks.
    # Somebody else's task id simply behaves like a missing one (404).
    def get_queryset(self):
        return Task.objects.filter(task_owner=self.request.user).order_by('id')

    # Level 216: POST -> the new task is owned by whoever is logged in
    def perform_create(self, serializer):
        serializer.save(task_owner=self.request.user)
