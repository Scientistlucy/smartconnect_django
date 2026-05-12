from django.urls import path
from . import views

urlpatterns = [
    path('conversations/', views.get_conversations, name='conversations'),
    path('conversations/<int:conversation_id>/messages/', views.get_messages, name='messages'),
    path('conversations/create/', views.create_conversation, name='create_conversation'),
    path('users/', views.get_users, name='users'),
    path('ai-chat/', views.ai_chat),
]