"""Real WhatsApp & SMS delivery helper (Green-API WhatsApp, Twilio, httpSMS, SMSGate, SMSMisr, webhook)."""

import base64
import json
import urllib.error
import urllib.parse
import urllib.request
from abc import ABC, abstractmethod

from django.conf import settings

GATEWAY_TIMEOUT_SECONDS = 15


class SMSDeliveryError(Exception):
    """Raised when SMS gateway configuration or delivery fails."""

    DEFAULT_USER_MESSAGE = (
        'Could not send the verification code right now. '
        'Please double-check your phone number and try again in a moment.'
    )

    def __init__(self, message, *, user_message=None):
        super().__init__(message)
        self.user_message = user_message or self.DEFAULT_USER_MESSAGE


def _cfg(name, default=''):
    return (getattr(settings, name, default) or '').strip()


def to_e164_egypt(phone_number):
    """Convert normalized Egyptian phone numbers (e.g. 01012345678) to +201012345678."""
    from .services import normalize_phone, to_ascii_digits

    raw = to_ascii_digits((phone_number or '').strip())
    if raw.startswith('+') and len(raw) >= 10:
        return '+' + ''.join(ch for ch in raw if ch.isdigit())
    digits = normalize_phone(raw)
    if digits.startswith('01') and len(digits) == 11:
        return '+2' + digits
    if digits.startswith('20') and len(digits) >= 12:
        return '+' + digits
    return '+' + digits if digits else raw


def _post_json(url, payload, headers, provider_name):
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode('utf-8'),
        headers={
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'User-Agent': 'OneDayHospital/1.0',
            **headers,
        },
        method='POST',
    )
    try:
        with urllib.request.urlopen(req, timeout=GATEWAY_TIMEOUT_SECONDS) as resp:
            raw = resp.read().decode('utf-8', errors='replace')
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                return raw or True
            if isinstance(parsed, dict) and parsed.get('success') is False:
                raise SMSDeliveryError(parsed.get('error') or f'{provider_name} rejected message.')
            return parsed
    except SMSDeliveryError:
        raise
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode('utf-8', errors='replace')
        raise SMSDeliveryError(f'{provider_name} error ({exc.code}): {raw}') from exc
    except Exception as exc:
        raise SMSDeliveryError(f'Could not reach {provider_name}: {exc}') from exc


class MessageGateway(ABC):
    """One configured transport. All destinations are normalized before dispatch."""

    name: str | None
    required_settings: tuple[str, ...]
    channel = 'sms'
    login_template = 'Your One Day Hospital login OTP is {code}. Valid for {ttl} minutes.'

    @abstractmethod
    def send(self, to_phone: str, message: str) -> object:
        """Return the provider response or raise SMSDeliveryError."""


class MessageSender:
    def __init__(self, gateway: MessageGateway):
        self.gateway = gateway

    def send(self, phone_number: str, message: str) -> object:
        return self.gateway.send(to_e164_egypt(phone_number), message)

    def send_login_code(self, phone_number, code, ttl):
        return self.send(phone_number, self.gateway.login_template.format(code=code, ttl=ttl))


class GreenAPIGateway(MessageGateway):
    name = 'greenapi'
    required_settings = ('GREENAPI_ID_INSTANCE', 'GREENAPI_API_TOKEN')
    channel = 'whatsapp'
    login_template = (
        'One Day Hospital\n'
        'Your login verification code (OTP) is: *{code}*\n'
        'Valid for {ttl} minutes. Do not share this code with anyone.'
    )

    def send(self, to_phone: str, message: str) -> object:
        api_url = (_cfg('GREENAPI_URL') or 'https://api.green-api.com').rstrip('/')
        instance_id = _cfg('GREENAPI_ID_INSTANCE')
        token = _cfg('GREENAPI_API_TOKEN')
        url = f'{api_url}/waInstance{instance_id}/sendMessage/{token}'
        chat_id = f'{to_phone.lstrip("+")}@c.us'
        return _post_json(
            url,
            {'chatId': chat_id, 'message': message},
            {},
            'WhatsApp (Green-API)',
        )


class TwilioGateway(MessageGateway):
    name = 'twilio'
    required_settings = ('TWILIO_ACCOUNT_SID', 'TWILIO_AUTH_TOKEN', 'TWILIO_FROM_NUMBER')

    def send(self, to_phone: str, message: str) -> object:
        sid = _cfg('TWILIO_ACCOUNT_SID')
        token = _cfg('TWILIO_AUTH_TOKEN')
        from_num = _cfg('TWILIO_FROM_NUMBER')
        url = f'https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json'
        data = urllib.parse.urlencode(
            {
                'To': to_phone,
                'From': from_num,
                'Body': message,
            }
        ).encode('utf-8')
        auth = base64.b64encode(f'{sid}:{token}'.encode()).decode('ascii')
        req = urllib.request.Request(
            url,
            data=data,
            headers={
                'Authorization': f'Basic {auth}',
                'Content-Type': 'application/x-www-form-urlencoded',
            },
            method='POST',
        )
        try:
            with urllib.request.urlopen(req, timeout=GATEWAY_TIMEOUT_SECONDS) as resp:
                body = json.loads(resp.read().decode('utf-8'))
                return body.get('sid')
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode('utf-8', errors='replace')
            try:
                err_msg = json.loads(raw).get('message') or raw
            except ValueError, AttributeError, RecursionError:
                err_msg = raw or str(exc)
            raise SMSDeliveryError(f'Twilio SMS failed: {err_msg}') from exc
        except Exception as exc:
            raise SMSDeliveryError(f'Could not reach Twilio SMS API: {exc}') from exc


class HttpSMSGateway(MessageGateway):
    name = 'httpsms'
    required_settings = ('HTTPSMS_API_KEY', 'HTTPSMS_FROM_NUMBER')

    @staticmethod
    def sender_numbers(to_phone):
        primary = to_e164_egypt(_cfg('HTTPSMS_FROM_NUMBER'))
        fallback = to_e164_egypt(_cfg('HTTPSMS_FALLBACK_FROM_NUMBER'))
        if not fallback or fallback == primary:
            return (primary,)
        # Prefer the other SIM when the recipient is the primary number.
        if to_phone == primary:
            return fallback, primary
        return primary, fallback

    def send(self, to_phone: str, message: str) -> object:
        last_error = None
        for sender in self.sender_numbers(to_phone):
            try:
                return _post_json(
                    'https://api.httpsms.com/v1/messages/send',
                    {'content': message, 'from': sender, 'to': to_phone},
                    {'x-api-key': _cfg('HTTPSMS_API_KEY')},
                    'httpSMS',
                )
            except SMSDeliveryError as exc:
                last_error = exc
        raise last_error


class SMSGateGateway(MessageGateway):
    name = 'smsgate'
    required_settings = ('SMSGATE_USERNAME', 'SMSGATE_PASSWORD')

    def send(self, to_phone: str, message: str) -> object:
        url = _cfg('SMSGATE_URL') or 'https://api.sms-gate.app/3rdparty/v1/message'
        creds = f'{_cfg("SMSGATE_USERNAME")}:{_cfg("SMSGATE_PASSWORD")}'
        auth = base64.b64encode(creds.encode('utf-8')).decode('ascii')
        return _post_json(
            url,
            {'message': message, 'phoneNumbers': [to_phone]},
            {'Authorization': f'Basic {auth}'},
            'Android SMSGate',
        )


class SMSMisrGateway(MessageGateway):
    name = 'smsmisr'
    required_settings = ('SMSMISR_USERNAME', 'SMSMISR_PASSWORD', 'SMSMISR_SENDER')

    def send(self, to_phone: str, message: str) -> object:
        mobile = to_phone.lstrip('+')
        payload = {
            'environment': _cfg('SMSMISR_ENVIRONMENT') or '1',
            'username': _cfg('SMSMISR_USERNAME'),
            'password': _cfg('SMSMISR_PASSWORD'),
            'language': '1',
            'sender': _cfg('SMSMISR_SENDER'),
            'mobile': mobile,
            'message': message,
        }
        resp = _post_json('https://smsmisr.com/api/SMS/', payload, {}, 'SMSMisr')
        if isinstance(resp, dict) and str(resp.get('code', '')) not in ('', '1901', '6000'):
            raise SMSDeliveryError(f'SMSMisr rejected message (code {resp.get("code")}): {resp}')
        return resp


class WebhookGateway(MessageGateway):
    name = 'webhook'
    required_settings = ('SMS_WEBHOOK_URL',)

    def send(self, to_phone: str, message: str) -> object:
        url = _cfg('SMS_WEBHOOK_URL')
        api_key = _cfg('SMS_WEBHOOK_API_KEY')
        payload = {'phone': to_phone, 'to': to_phone, 'message': message}
        headers = {}
        if api_key:
            payload['key'] = api_key
            headers['Authorization'] = f'Bearer {api_key}'
        return _post_json(url, payload, headers, 'SMS gateway')


class UnconfiguredGateway(MessageGateway):
    """Report a missing provider through the same failure path as an unavailable one."""

    name = None
    required_settings = ()

    def send(self, to_phone: str, message: str) -> object:
        raise SMSDeliveryError(
            'WhatsApp / SMS gateway is not configured. Configure Green-API, Twilio, httpSMS, '
            'Android SMSGate, SMSMisr, or SMS_WEBHOOK_URL in src/Backend/.env.',
            user_message=(
                'Phone verification is currently unavailable. '
                'Please sign in with your email and password or contact support.'
            ),
        )


class GatewayFactory:
    # The first fully configured provider wins, even if several are available.
    providers = (
        GreenAPIGateway,
        TwilioGateway,
        HttpSMSGateway,
        SMSGateGateway,
        SMSMisrGateway,
        WebhookGateway,
    )

    @classmethod
    def create(cls) -> MessageGateway:
        for provider in cls.providers:
            if all(_cfg(key) for key in provider.required_settings):
                return provider()
        return UnconfiguredGateway()


def active_sms_provider():
    return GatewayFactory.create().name


def delivery_channel():
    return GatewayFactory.create().channel


def is_sms_configured():
    return active_sms_provider() is not None


def send_sms(phone_number, message):
    """Deliver a real WhatsApp or SMS message to the configured provider."""
    return MessageSender(GatewayFactory.create()).send(phone_number, message)
