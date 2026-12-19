"""
JSON API used by the React front end (Levels 213-228).
Authentication is Django's session cookie, so the React side must use
axios with `withCredentials: true` and the csrftoken -> X-CSRFToken settings.
"""
import logging
import smtplib

from django.conf import settings
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.middleware.csrf import get_token
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from .models import User
from .serializers import (
    ChangePasswordSerializer, ForgotPasswordSerializer, LoginSerializer,
    ProfileSerializer, ResetPasswordSerializer, UserSerializer,
)
from .verification import check_challenge, clear_challenge, generate_code, start_challenge

logger = logging.getLogger(__name__)

PASSWORD_RESET_KEY = 'password_reset'


class UserViewSet(mixins.CreateModelMixin, viewsets.GenericViewSet):
    """
    POST   /api/users/                  register                       (Level 217)
    GET    /api/users/me/               who am I                       (Levels 218-223)
    PATCH  /api/users/me/               edit profile + picture         (Levels 224, 226)
    POST   /api/users/change-password/  change password                (Level 225)
    POST   /api/users/forgot-password/  email a verification code      (Levels 227-228)
    POST   /api/users/reset-password/   set a new password with a code (Levels 227-228)

    There is deliberately no "list all users" endpoint.
    """
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [AllowAny]
    throttle_scope = None  # actions can override it (forgot_password does)

    @action(detail=False, methods=['get', 'patch'], serializer_class=ProfileSerializer)
    def me(self, request):
        # The React app calls this on every page load. Make sure the browser gets the
        # csrftoken cookie it needs for later POST / PATCH / DELETE requests.
        get_token(request)
        user = request.user

        if request.method == 'PATCH':
            if not user.is_authenticated:
                return Response({'message': 'Authentication required'}, status=status.HTTP_403_FORBIDDEN)
            serializer = self.get_serializer(user, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)  # 400 + the errors, instead of silently ignoring them
            serializer.save()
            return Response(serializer.data)

        if not user.is_authenticated:
            # same shape the front end uses for "nobody logged in": { id: null, username: '' }
            return Response({'id': None, 'username': ''})
        return Response(self.get_serializer(user).data)

    @action(detail=False, methods=['post'], url_path='change-password',
            permission_classes=[IsAuthenticated], serializer_class=ChangePasswordSerializer)
    def change_password(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user

        if not user.check_password(serializer.validated_data['old_password']):
            return Response({'message': 'Old password is incorrect'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            validate_password(serializer.validated_data['new_password'], user=user)
        except DjangoValidationError as e:
            return Response({'message': e.messages[0], 'new_password': list(e.messages)},
                            status=status.HTTP_400_BAD_REQUEST)

        user.set_password(serializer.validated_data['new_password'])
        user.save()
        # Django ends the session when the password changes - this keeps the user logged in
        update_session_auth_hash(request, user)
        return Response({'message': 'Password changed successfully'})

    @action(detail=False, methods=['post'], url_path='forgot-password',
            serializer_class=ForgotPasswordSerializer,
            throttle_classes=[ScopedRateThrottle], throttle_scope='password_reset')
    def forgot_password(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data['email']

        # Works for people who are NOT logged in (that is the whole point of "forgot password").
        # The answer is identical whether or not the email is registered, so nobody can use
        # this endpoint to find out which emails have accounts.
        response = Response({'message': 'Verification code sent, check your email'})

        matches = list(User.objects.filter(email__iexact=email, is_active=True)[:2])
        if len(matches) != 1:  # unknown email, or an email shared by several accounts: send nothing
            return response
        user = matches[0]

        code = generate_code(length=6, digits_only=True)
        start_challenge(request.session, PASSWORD_RESET_KEY, code, user_id=user.pk)

        try:
            send_mail(
                subject='Verification Code',
                message=f"Your verification code is {code}",
                from_email=settings.EMAIL_HOST_USER,
                recipient_list=[user.email],
            )
        except (smtplib.SMTPException, OSError):
            logger.exception('could not send the password reset email')
            clear_challenge(request.session, PASSWORD_RESET_KEY)
            return Response({'message': "We couldn't send the email, please try again later"},
                            status=status.HTTP_502_BAD_GATEWAY)

        return response

    @action(detail=False, methods=['post'], url_path='reset-password',
            serializer_class=ResetPasswordSerializer)
    def reset_password(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        ok, reason, payload = check_challenge(
            request.session, PASSWORD_RESET_KEY, serializer.validated_data['user_verification_code']
        )
        if not ok:
            messages = {
                'wrong': 'Invalid Verification Code',
                'expired': 'This code has expired, request a new one',
                'locked': 'Too many wrong attempts, request a new code',
                'missing': 'Request a verification code first',
            }
            return Response({'message': messages[reason]}, status=status.HTTP_400_BAD_REQUEST)

        user = User.objects.filter(pk=payload['user_id'], is_active=True).first()
        if user is None:
            clear_challenge(request.session, PASSWORD_RESET_KEY)
            return Response({'message': 'Request a verification code first'}, status=status.HTTP_400_BAD_REQUEST)

        new_password = serializer.validated_data['new_password']
        try:
            validate_password(new_password, user=user)
        except DjangoValidationError as e:
            # the code stays valid, so the user can simply try again with a better password
            return Response({'message': e.messages[0], 'new_password': list(e.messages)},
                            status=status.HTTP_400_BAD_REQUEST)

        user.set_password(new_password)
        user.save()
        clear_challenge(request.session, PASSWORD_RESET_KEY)
        login(request, user)
        return Response({'message': 'Password updated successfully'})


class LoginViewSet(viewsets.GenericViewSet):
    """POST /api/login/  {username, password}  (Levels 218-219)"""
    serializer_class = LoginSerializer
    permission_classes = [AllowAny]

    def create(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = authenticate(
            request,
            username=serializer.validated_data['username'],
            password=serializer.validated_data['password'],
        )
        if user is not None:
            login(request, user)
            # return the profile (never the password) so the front end can use it right away
            return Response(ProfileSerializer(user, context={'request': request}).data,
                            status=status.HTTP_200_OK)

        return Response({'error': "Couldn't find user"}, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
def logout_view(request):
    """POST /api/logout/  (Level 221)"""
    logout(request)
    return Response({'message': 'Log out successful'})
