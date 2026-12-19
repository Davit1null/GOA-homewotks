from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import User

MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5 MB


class UserSerializer(serializers.ModelSerializer):
    """Level 217 - registration (POST /api/users/)."""
    email = serializers.EmailField(required=True)

    class Meta:
        model = User
        fields = ['id', 'first_name', 'last_name', 'username', 'email', 'password', 'profile_picture']
        extra_kwargs = {
            'password': {'write_only': True},        # never sent back to the client
            'profile_picture': {'read_only': True},  # set later through PATCH /api/users/me/
        }

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError('a user with this email already exists')
        return value

    def validate(self, attrs):
        # Django's own password rules (length, too common, all numeric, similar to username...)
        candidate = User(
            username=attrs.get('username', ''),
            email=attrs.get('email', ''),
            first_name=attrs.get('first_name', ''),
            last_name=attrs.get('last_name', ''),
        )
        try:
            validate_password(attrs['password'], user=candidate)
        except DjangoValidationError as e:
            raise serializers.ValidationError({'password': list(e.messages)})
        return attrs

    def create(self, validated_data):
        # create_user hashes the password (a plain .create() would store it as readable text)
        return User.objects.create_user(**validated_data)


class ProfileSerializer(serializers.ModelSerializer):
    """Levels 221/224/226 - the logged in user's profile (GET / PATCH /api/users/me/)."""

    class Meta:
        model = User
        # no password here: passwords only change through /api/users/change-password/
        # (a PATCH with a raw "password" value would otherwise be saved unhashed)
        fields = ['id', 'first_name', 'last_name', 'username', 'email', 'profile_picture']

    def validate_email(self, value):
        if value and User.objects.filter(email__iexact=value).exclude(pk=self.instance.pk).exists():
            raise serializers.ValidationError('a user with this email already exists')
        return value

    def validate_profile_picture(self, value):
        if value and value.size > MAX_IMAGE_SIZE:
            raise serializers.ValidationError('image is too large (max 5 MB)')
        return value


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True, style={'input_type': 'password'})


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()


class ResetPasswordSerializer(serializers.Serializer):
    user_verification_code = serializers.CharField()
    new_password = serializers.CharField(write_only=True)
