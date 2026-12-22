import logging
import uuid

from django.conf import settings as dj_settings
from django.core.mail import EmailMessage, get_connection
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts import services as account_services
from accounts import sms
from accounts.permissions import IsAdmin

from . import assistant, services
from .models import ChatMessage, ContactMessage

logger = logging.getLogger(__name__)


class PublicSettingsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        data = {k: v for k, v in services.all_settings().items() if k in services.PUBLIC_SETTING_KEYS}
        data['time_zone'] = dj_settings.TIME_ZONE
        data.update(assistant.public_assistant_settings())
        data['phone_otp_enabled'] = sms.is_sms_configured()
        data['email_enabled'] = account_services.otp_mail_available()
        data['google_client_id'] = getattr(dj_settings, 'GOOGLE_CLIENT_ID', '')
        data['google_oauth_enabled'] = bool(data['google_client_id'])
        data['apple_client_id'] = getattr(dj_settings, 'APPLE_CLIENT_ID', '')
        data['apple_oauth_enabled'] = bool(data['apple_client_id'])
        return Response(data)


class SystemSettingsView(APIView):
    def get_permissions(self):
        return [IsAuthenticated()] if self.request.method == 'GET' else [IsAdmin()]

    def get(self, request):
        data = services.all_settings()
        data['time_zone'] = dj_settings.TIME_ZONE
        data.update(assistant.public_assistant_settings())
        return Response(data)

    def put(self, request):
        data = services.update_settings(request.data, request.user)
        data['time_zone'] = dj_settings.TIME_ZONE
        data.update(assistant.public_assistant_settings())
        return Response(data)

    patch = put


class RolePermissionsView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        return Response(
            {
                'roles': services.ROLES,
                'resources': services.PERMISSION_RESOURCES,
                'actions': services.PERMISSION_ACTIONS,
                'permissions': services.get_role_permissions(),
            }
        )

    def put(self, request):
        return Response({'permissions': services.update_role_permissions(request.data, request.user)})

    patch = put


class AssistantChatView(APIView):
    """Bilingual hospital chatbot backed by live PostgreSQL data and ChatMessage logs."""

    permission_classes = [AllowAny]

    def _session_id(self, raw):
        sid = str(raw or '').strip()[:64]
        return sid or uuid.uuid4().hex

    def get(self, request):
        sid = str(request.query_params.get('session_id') or '').strip()[:64]
        lang = request.query_params.get('lang', 'en')
        user = request.user if request.user.is_authenticated else None
        if not sid:
            return Response(
                {
                    'session_id': uuid.uuid4().hex,
                    'messages': [],
                    'suggestions': assistant._default_suggestions(lang == 'ar', user),
                }
            )
        rows = ChatMessage.objects.filter(session_id=sid, user=user).order_by('created_at', 'pk')[:50]
        return Response(
            {
                'session_id': sid,
                'messages': [
                    {
                        'id': m.pk,
                        'sender': m.sender,
                        'message': m.message,
                        'actions': (m.metadata or {}).get('actions', []),
                        'source': (m.metadata or {}).get('source'),
                        'created_at': m.created_at,
                    }
                    for m in rows
                ],
                'suggestions': assistant._default_suggestions(lang == 'ar', user),
            }
        )

    def post(self, request):
        message = (request.data.get('message') or '').strip()
        if not message:
            raise ValidationError({'message': 'Please enter a message.'})
        if len(message) > 1000:
            raise ValidationError({'message': 'Message is too long (max 1000 characters).'})
        sid = self._session_id(request.data.get('session_id'))
        lang = request.data.get('lang', 'en')
        user = request.user if request.user.is_authenticated else None

        recent_rows = list(
            ChatMessage.objects.filter(session_id=sid, user=user).order_by('-created_at', '-pk')[:10]
        )
        history = [
            {'sender': m.sender, 'message': m.message}
            for m in reversed(recent_rows)
            if (m.metadata or {}).get('source') != 'appointments'
        ]

        ChatMessage.objects.create(
            session_id=sid,
            user=user,
            sender=ChatMessage.Sender.USER,
            message=message,
        )
        result = assistant.generate_assistant_reply(
            message,
            user=user,
            lang=lang,
            history=history,
            allow_external=request.data.get('use_ai') is True,
        )
        bot_msg = ChatMessage.objects.create(
            session_id=sid,
            user=user,
            sender=ChatMessage.Sender.BOT,
            message=result['reply'],
            metadata={
                'actions': result['actions'],
                'suggestions': result['suggestions'],
                'source': result.get('source', 'database'),
            },
        )
        return Response(
            {
                'session_id': sid,
                'message_id': bot_msg.pk,
                'source': bot_msg.metadata['source'],
                'reply': result['reply'],
                'actions': result['actions'],
                'suggestions': result['suggestions'],
                'created_at': bot_msg.created_at,
            },
            status=status.HTTP_201_CREATED,
        )

    def delete(self, request):
        sid = str(request.query_params.get('session_id') or '').strip()[:64]
        if sid:
            user = request.user if request.user.is_authenticated else None
            ChatMessage.objects.filter(session_id=sid, user=user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ContactMessageView(APIView):
    """Receive Contact Us / IT Support / Help messages, store them, and email support."""

    permission_classes = [AllowAny]

    def post(self, request):
        name = account_services.validate_full_name(request.data.get('name'))
        email = account_services.normalize_email(request.data.get('email'))
        subject = (request.data.get('subject') or '').strip()
        message = (request.data.get('message') or '').strip()
        source = (request.data.get('source') or ContactMessage.Source.CONTACT).strip().lower()
        if source not in (ContactMessage.Source.CONTACT, ContactMessage.Source.IT_SUPPORT):
            source = ContactMessage.Source.CONTACT

        if not subject or len(subject) < 2:
            raise ValidationError({'subject': 'Please enter a subject (at least 2 characters).'})
        if len(subject) > 200:
            raise ValidationError({'subject': 'Subject is too long (max 200 characters).'})
        if not message or len(message) < 5:
            raise ValidationError({'message': 'Please enter your message (at least 5 characters).'})
        if len(message) > 3000:
            raise ValidationError({'message': 'Message is too long (max 3000 characters).'})

        user = request.user if request.user.is_authenticated else None
        backend = dj_settings.EMAIL_BACKEND
        if source == ContactMessage.Source.IT_SUPPORT:
            support_email = dj_settings.SUPPORT_EMAIL
        else:
            support_email = services.get_setting('support_email')
            if dj_settings.CONTACT_US_SMTP_ENABLED:
                backend = 'django.core.mail.backends.smtp.EmailBackend'

        deliver = bool(support_email) and backend != 'django.core.mail.backends.dummy.EmailBackend'

        record = ContactMessage.objects.create(
            name=name,
            email=email,
            subject=subject,
            message=message,
            source=source,
            user=user,
            emailed_to='',
        )

        if not deliver:
            return Response(
                {
                    'id': record.pk,
                    'detail': 'Message saved. Email delivery is disabled.',
                },
                status=status.HTTP_201_CREATED,
            )

        source_label = 'IT Support / Help' if source == ContactMessage.Source.IT_SUPPORT else 'Contact Us'
        sender_info = f'{name} <{email}>'
        if user is not None:
            sender_info += f' (Role: {user.role}, ID: {user.display_id})'

        email_body = (
            f'New {source_label} message from One Day Hospital Website\n'
            f'--------------------------------------------------------\n'
            f'From: {sender_info}\n'
            f'Source: {source_label}\n'
            f'Subject: {subject}\n\n'
            f'Message:\n{message}\n'
        )
        try:
            mail = EmailMessage(
                subject=f'[One Day Hospital - {source_label}] {subject}',
                body=email_body,
                from_email=dj_settings.DEFAULT_FROM_EMAIL,
                to=[support_email],
                reply_to=[email],
                connection=get_connection(backend=backend),
            )
            if not mail.send(fail_silently=False):
                raise RuntimeError('Support email was not accepted.')
        except Exception:
            logger.exception('Failed to send support inquiry email for ContactMessage #%s', record.pk)
            return Response(
                {'detail': 'Could not send your message right now. Please try again later.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        record.emailed_to = support_email
        record.save(update_fields=['emailed_to'])
        return Response(
            {
                'id': record.pk,
                'detail': 'Message sent! Our support team will reply shortly.',
            },
            status=status.HTTP_201_CREATED,
        )
