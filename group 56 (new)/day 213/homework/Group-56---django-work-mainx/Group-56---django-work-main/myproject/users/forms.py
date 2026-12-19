from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import User

# Meta Class -> lets us build a form straight from the database model

FORBIDDEN_USERNAME_CHARS = '0123456789@#$'
MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5 MB


def check_username_chars(username):
    for char in username:
        if char in FORBIDDEN_USERNAME_CHARS:
            raise forms.ValidationError("username shouldn't contain numbers or symbols")
    return username


def check_gmail(email):
    if email.split('@')[-1].lower() != 'gmail.com':
        raise forms.ValidationError("email should end with gmail.com")
    return email


def check_age(age):
    if age is not None and not 1 <= age <= 120:
        raise forms.ValidationError("age should be between 1 and 120")
    return age


def check_image_size(image):
    if image and hasattr(image, 'size') and image.size > MAX_IMAGE_SIZE:
        raise forms.ValidationError("image is too large (max 5 MB)")
    return image


class RegisterForm(UserCreationForm):
    """
    Level 211: built on Django's UserCreationForm (password1 + password2, hashing and
    Django's password validators come for free) + the Level 207 custom validations.
    """
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'age')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['email'].required = True  # we send the verification code there

    def clean_username(self):
        username = super().clean_username()  # keeps Django's case-insensitive uniqueness check
        if username is None:  # ... which records its own error and returns None for a duplicate
            return username
        return check_username_chars(username)

    def clean_email(self):
        email = check_gmail(self.cleaned_data.get('email'))
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("a user with this email already exists")
        return email

    def clean_age(self):
        return check_age(self.cleaned_data.get('age'))

    def clean_password1(self):
        password = self.cleaned_data.get('password1')

        if len(password) < 8:
            raise forms.ValidationError("password should be at least 8 characters long")

        if not any(char in '0123456789' for char in password):
            raise forms.ValidationError("password should contain at least 1 number")

        return password


class ProfileEditForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'age', 'profile_picture')

    # the registration rules are only enforced on values the user actually changes,
    # so older accounts that don't follow them can still edit their other fields
    def clean_username(self):
        username = self.cleaned_data.get('username')
        if 'username' in self.changed_data:
            check_username_chars(username)
        return username

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if 'email' in self.changed_data and email:
            check_gmail(email)
            if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
                raise forms.ValidationError("a user with this email already exists")
        return email

    def clean_age(self):
        return check_age(self.cleaned_data.get('age'))

    def clean_profile_picture(self):
        return check_image_size(self.cleaned_data.get('profile_picture'))
