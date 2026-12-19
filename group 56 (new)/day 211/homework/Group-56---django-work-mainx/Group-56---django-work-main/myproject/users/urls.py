from django.urls import path
from . import views


# user/           -> all users
# user/<id>/      -> one user's page
# user/register/  -> registration (+ email verification at user/verification/)
# user/login/     -> login
# user/profile/   -> the logged in user's page
# user/edit/      -> profile editing (incl. profile picture)
# user/password/  -> change password


urlpatterns = [
    path('', views.all_users, name='main_users'),
    path('register/', views.register_user, name='add_user'),
    path('edit/', views.edit_user, name='edit_user'),
    path('password/', views.change_password, name='password_change'),
    path('<int:id>/', views.user_info, name='user_info'),
    path('login/', views.login_user, name='user_login'),
    path('profile/', views.user_profile, name='user_profile'),
    path('logout/', views.logout_user, name='logout_user'),
    path('verification/', views.verify_user, name='verification'),
]
