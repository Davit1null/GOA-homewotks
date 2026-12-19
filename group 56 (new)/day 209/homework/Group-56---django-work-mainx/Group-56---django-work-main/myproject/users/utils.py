from django.shortcuts import get_object_or_404
from .models import User


def get_all_users():
    return User.objects.all()


def get_user_info(id):
    # 404 page instead of a crash (500) when the id doesn't exist
    return get_object_or_404(User, id=id)
