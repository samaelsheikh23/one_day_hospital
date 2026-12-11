from django.conf import settings
from django.db import models


class SystemSetting(models.Model):
    """Key/value store for hospital-wide settings (see core.services)."""

    key = models.CharField(max_length=100, unique=True)
    value = models.JSONField()
    description = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='+',
    )

    def __str__(self):
        return self.key


class ChatMessage(models.Model):
    """Persisted assistant chat messages linked to a browser session and optional user."""

    class Sender(models.TextChoices):
        USER = 'user', 'User'
        BOT = 'bot', 'Bot'

    session_id = models.CharField(max_length=64, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='chat_messages',
    )
    sender = models.CharField(max_length=10, choices=Sender.choices)
    message = models.TextField()
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'pk']
        indexes = [models.Index(fields=['session_id', 'created_at'])]

    def __str__(self):
        return f'{self.session_id} [{self.sender}]: {self.message[:40]}'


class ContactMessage(models.Model):
    """Contact Us & IT Support / Help inquiries forwarded to support email."""

    class Source(models.TextChoices):
        CONTACT = 'contact', 'Contact Us'
        IT_SUPPORT = 'it_support', 'IT Support / Help'

    name = models.CharField(max_length=150)
    email = models.EmailField()
    subject = models.CharField(max_length=200)
    message = models.TextField()
    source = models.CharField(max_length=20, choices=Source.choices, default=Source.CONTACT)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='contact_messages',
    )
    emailed_to = models.EmailField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-pk']

    def __str__(self):
        return f'{self.source}: {self.subject} ({self.email})'
