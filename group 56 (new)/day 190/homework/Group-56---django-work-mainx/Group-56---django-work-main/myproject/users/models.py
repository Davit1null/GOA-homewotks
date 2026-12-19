from django.db import models
from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    age = models.IntegerField(null=True, blank=True)
    # Level 204 #11 / Level 226: profile picture upload (needs Pillow, files go to MEDIA_ROOT/profiles/)
    profile_picture = models.ImageField(upload_to='profiles/', null=True, blank=True)
