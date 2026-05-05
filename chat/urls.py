from django.urls import path

from .views import ChatView, chat_ui

urlpatterns = [
    path('', chat_ui, name='chat-ui'),
    path('api/chat/', ChatView.as_view(), name='chat'),
]

