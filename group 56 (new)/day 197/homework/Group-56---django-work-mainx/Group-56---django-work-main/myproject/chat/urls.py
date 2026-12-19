from django.urls import path
from . import views

urlpatterns = [
    path('', views.chat_room, name='chat_room'),
    path('messages/', views.chat_messages, name='chat_messages'),
]
