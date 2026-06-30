from django.urls import path
from .views import create_session, chat_ai, list_sessions, get_messages

urlpatterns = [
    path('create_session/', create_session),
    path('get_messages/<int:session_id>/', get_messages),
    path('list_sessions/', list_sessions),
    path('chat/', chat_ai),
]