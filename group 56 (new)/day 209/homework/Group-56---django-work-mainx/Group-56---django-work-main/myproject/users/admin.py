from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User


# UserAdmin (instead of a bare register) hashes passwords properly when you create/edit
# users in the admin panel, and shows our extra fields.
@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ('Extra', {'fields': ('age', 'profile_picture')}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Extra', {'fields': ('email', 'age', 'profile_picture')}),
    )
    list_display = ('username', 'email', 'age', 'is_staff')


# python manage.py createsuperuser  -> creates the main admin who can manage the whole website
