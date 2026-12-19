from rest_framework import serializers
from .models import Task


# serializer -> converts python objects to JSON (and validates incoming JSON)
class TaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = Task
        fields = '__all__'
        # the owner is never taken from the request body - it is always the logged in user
        read_only_fields = ('task_owner',)
