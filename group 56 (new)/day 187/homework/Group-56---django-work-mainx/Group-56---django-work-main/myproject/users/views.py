import smtplib

from django.conf import settings
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.contrib.auth.hashers import make_password
from django.core.mail import send_mail
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import RegisterForm, ProfileEditForm
from .models import User
from .utils import get_all_users, get_user_info
from .verification import check_challenge, clear_challenge, generate_code, start_challenge

REGISTRATION_KEY = 'registration'


# context -> information passed to the template when rendering (3rd argument of render, always a dict)
def all_users(request):
    return render(request, 'users_index.html', {
        'all_users': get_all_users()
    })


def register_user(request):
    if request.user.is_authenticated:
        return redirect('user_profile')

    form = RegisterForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        code = generate_code()
        data = form.cleaned_data

        # Everything needed to create the account is parked in the session until the email
        # is verified. Only the password *hash* is stored, never the raw password.
        user_info = {
            'username': data['username'],
            'first_name': data['first_name'],
            'last_name': data['last_name'],
            'email': data['email'],
            'age': data['age'],
            'password': make_password(data['password1']),
        }
        start_challenge(request.session, REGISTRATION_KEY, code, user_info=user_info)

        try:
            send_mail(
                subject='verification code',
                message=f"Your verification code is {code}",
                from_email=settings.EMAIL_HOST_USER,
                recipient_list=[data['email']],
            )
        except (smtplib.SMTPException, OSError):
            clear_challenge(request.session, REGISTRATION_KEY)
            form.add_error(None, "We couldn't send the verification email. Please try again later.")
        else:
            return redirect('verification')

    return render(request, 'users_registration.html', {
        'register_form': form
    })


def verify_user(request):
    if REGISTRATION_KEY not in request.session:
        return redirect('add_user')

    if request.method == 'POST':
        ok, reason, payload = check_challenge(
            request.session, REGISTRATION_KEY, request.POST.get('user_verification_input')
        )

        if ok:
            info = payload['user_info']
            clear_challenge(request.session, REGISTRATION_KEY)

            # somebody could have taken the username/email while the code was in the mail
            if (User.objects.filter(username__iexact=info['username']).exists()
                    or User.objects.filter(email__iexact=info['email']).exists()):
                return render(request, 'user_verification.html', {
                    'error': 'that username or email was taken in the meantime, please register again',
                    'restart': True,
                })

            user = User(
                username=info['username'],
                first_name=info['first_name'],
                last_name=info['last_name'],
                email=info['email'],
                age=info['age'],
            )
            user.password = info['password']  # already hashed
            user.save()
            return redirect('user_login')

        messages = {
            'wrong': 'incorrect code',
            'expired': 'this code has expired, please register again',
            'locked': 'too many wrong attempts, please register again',
            'missing': 'no verification in progress, please register again',
        }
        return render(request, 'user_verification.html', {
            'error': messages[reason],
            'restart': reason != 'wrong',
        })

    return render(request, 'user_verification.html')


def login_user(request):
    if request.user.is_authenticated:
        return redirect('user_profile')

    # Level 211: AuthenticationForm checks username + password (and is_active) for us
    form = AuthenticationForm(request, data=request.POST or None)

    if request.method == 'POST' and form.is_valid():
        login(request, form.get_user())

        next_url = request.POST.get('next') or request.GET.get('next')
        if next_url and url_has_allowed_host_and_scheme(
            next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
        ):
            return redirect(next_url)
        return redirect('user_profile')

    return render(request, 'users_login.html', {
        'login_form': form,
        'next': request.GET.get('next', ''),
    })


@require_POST
def logout_user(request):
    logout(request)
    return redirect('main_users')


@login_required
def user_profile(request):
    return render(request, 'users_profile.html')


@login_required
def edit_user(request):
    # a fresh copy, so a form that fails validation can't leak half-edited values into request.user
    current_user = User.objects.get(pk=request.user.pk)
    form = ProfileEditForm(request.POST or None, request.FILES or None, instance=current_user)

    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('user_profile')

    return render(request, 'users_edit.html', {
        'profile_edit_form': form
    })


@login_required
def change_password(request):
    form = PasswordChangeForm(request.user, request.POST or None)

    if request.method == 'POST' and form.is_valid():
        user = form.save()
        # Django ends the session when the password changes; this keeps the user logged in
        update_session_auth_hash(request, user)
        return redirect('user_profile')

    return render(request, 'users_password_change.html', {
        'password_change_form': form
    })


def user_info(request, id):
    found_user = get_user_info(id=id)
    return render(request, 'users_details.html', {
        'user_info': found_user,
        'user_products': found_user.product_set.all().order_by('-id'),
    })
