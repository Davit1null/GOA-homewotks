from django.urls import include, path
from rest_framework.routers import DefaultRouter

from todo.views import TaskViewSet
from users.api import LoginViewSet, UserViewSet, logout_view

# the router creates the needed endpoints for every viewset by itself
router = DefaultRouter()
router.register('tasks', TaskViewSet, basename='task')
router.register('users', UserViewSet, basename='user')
router.register('login', LoginViewSet, basename='login')

urlpatterns = [
    path('', include(router.urls)),
    path('logout/', logout_view, name='logout'),
]
