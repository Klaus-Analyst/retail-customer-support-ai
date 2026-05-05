from django.db import models
from django.contrib.auth.models import User

class Conversation(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    active = models.BooleanField(default=True)

class Message(models.Model):
    conversation = models.ForeignKey(Conversation, related_name='messages', on_delete=models.CASCADE)
    sender = models.CharField(max_length=10)  # 'user' or 'bot'
    content = models.TextField()
    intent = models.CharField(max_length=50, blank=True)
    entities = models.JSONField(default=dict, blank=True)
    sentiment = models.CharField(max_length=20, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)