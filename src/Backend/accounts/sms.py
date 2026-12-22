"""Real WhatsApp & SMS delivery helper (Green-API WhatsApp, Twilio, httpSMS, SMSGate, SMSMisr, webhook)."""

import base64
import json
import urllib.error
import urllib.parse
import urllib.request
from uuid import UUID

from django.conf import settings

SMS_UNAVAILABLE = 'SMS delivery failed. Sign in with your password or use email OTP if available.'
HTTPSMS_FAILURES = {'failed', 'expired', 'cancelled'}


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
        with urllib.request.urlopen(req, timeout=15) as resp:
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


def active_sms_provider():
    """Return the name of the active real WhatsApp/SMS gateway, or None if unconfigured."""
    if _cfg('GREENAPI_ID_INSTANCE') and _cfg('GREENAPI_API_TOKEN'):
        return 'greenapi'
    if _cfg('TWILIO_ACCOUNT_SID') and _cfg('TWILIO_AUTH_TOKEN') and _cfg('TWILIO_FROM_NUMBER'):
        return 'twilio'
    if _cfg('HTTPSMS_API_KEY') and _cfg('HTTPSMS_FROM_NUMBER'):
        return 'httpsms'
    if _cfg('SMSGATE_USERNAME') and _cfg('SMSGATE_PASSWORD'):
        return 'smsgate'
    if _cfg('SMSMISR_USERNAME') and _cfg('SMSMISR_PASSWORD') and _cfg('SMSMISR_SENDER'):
        return 'smsmisr'
    if _cfg('SMS_WEBHOOK_URL'):
        return 'webhook'
    return None


def delivery_channel():
    """Return 'whatsapp' when a WhatsApp provider is active, otherwise 'sms'."""
    return 'whatsapp' if active_sms_provider() == 'greenapi' else 'sms'


def is_sms_configured():
    return active_sms_provider() is not None


def _send_via_greenapi(to_phone, message):
    api_url = (_cfg('GREENAPI_URL') or 'https://api.green-api.com').rstrip('/')
    instance_id = _cfg('GREENAPI_ID_INSTANCE')
    token = _cfg('GREENAPI_API_TOKEN')
    url = f'{api_url}/waInstance{instance_id}/sendMessage/{token}'
    chat_id = f"{to_phone.lstrip('+')}@c.us"
    return _post_json(
        url,
        {'chatId': chat_id, 'message': message},
        {},
        'WhatsApp (Green-API)',
    )


def _send_via_twilio(to_phone, message):
    sid = _cfg('TWILIO_ACCOUNT_SID')
    token = _cfg('TWILIO_AUTH_TOKEN')
    from_num = _cfg('TWILIO_FROM_NUMBER')
    url = f'https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json'
    data = urllib.parse.urlencode({
        'To': to_phone,
        'From': from_num,
        'Body': message,
    }).encode('utf-8')
    auth = base64.b64encode(f'{sid}:{token}'.encode('utf-8')).decode('ascii')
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
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = json.loads(resp.read().decode('utf-8'))
            return body.get('sid')
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode('utf-8', errors='replace')
        try:
            err_msg = json.loads(raw).get('message') or raw
        except Exception:
            err_msg = raw or str(exc)
        raise SMSDeliveryError(f'Twilio SMS failed: {err_msg}') from exc
    except Exception as exc:
        raise SMSDeliveryError(f'Could not reach Twilio SMS API: {exc}') from exc


def _send_via_httpsms(to_phone, message):
    primary = to_e164_egypt(_cfg('HTTPSMS_FROM_NUMBER'))
    fallback_raw = _cfg('HTTPSMS_FALLBACK_FROM_NUMBER')
    fallback = to_e164_egypt(fallback_raw) if fallback_raw else ''

    # Avoid sending from a SIM to itself when a second SIM is available.
    senders = [primary]
    if fallback and fallback != primary:
        if to_phone == primary:
            senders = [fallback, primary]
        else:
            senders.append(fallback)

    for index, sender in enumerate(senders):
        try:
            response = _post_json(
                'https://api.httpsms.com/v1/messages/send',
                {'content': message, 'from': sender, 'to': to_phone},
                {'x-api-key': _cfg('HTTPSMS_API_KEY')},
                'httpSMS',
            )
        except SMSDeliveryError as exc:
            # A timeout can mean the first SIM already queued the message.
            if index == 0 and len(senders) > 1 and getattr(exc.__cause__, 'code', None) in (400, 422):
                continue
            raise
        data = response.get('data') if isinstance(response, dict) else None
        if (not isinstance(data, dict) or response.get('status', 'success') != 'success'
                or data.get('status') in HTTPSMS_FAILURES):
            raise SMSDeliveryError('httpSMS did not accept the SMS.', user_message=SMS_UNAVAILABLE)
        try:
            return str(UUID(str(data.get('id'))))
        except ValueError:
            raise SMSDeliveryError('Missing httpSMS message ID.', user_message=SMS_UNAVAILABLE) from None


def httpsms_status(message_id):
    """Read one outgoing message. Never return or log the gateway's message content."""
    request = urllib.request.Request(
        f'https://api.httpsms.com/v1/messages/{UUID(message_id)}',
        headers={'x-api-key': _cfg('HTTPSMS_API_KEY'), 'Accept': 'application/json'},
    )
    try:
        with urllib.request.urlopen(request, timeout=4) as response:
            result = json.load(response)
    except (OSError, ValueError):
        return 'unknown'
    data = result.get('data') if isinstance(result, dict) else None
    if not isinstance(data, dict) or data.get('id') != message_id:
        return 'unknown'
    status = data.get('status')
    if status in HTTPSMS_FAILURES:
        return 'failed'
    return status if status in ('sent', 'delivered') else 'pending'


def _send_via_smsgate(to_phone, message):
    url = _cfg('SMSGATE_URL') or 'https://api.sms-gate.app/3rdparty/v1/message'
    creds = f"{_cfg('SMSGATE_USERNAME')}:{_cfg('SMSGATE_PASSWORD')}"
    auth = base64.b64encode(creds.encode('utf-8')).decode('ascii')
    return _post_json(
        url,
        {'message': message, 'phoneNumbers': [to_phone]},
        {'Authorization': f'Basic {auth}'},
        'Android SMSGate',
    )


def _send_via_smsmisr(to_phone, message):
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
        raise SMSDeliveryError(f"SMSMisr rejected message (code {resp.get('code')}): {resp}")
    return resp


def _send_via_webhook(to_phone, message):
    url = _cfg('SMS_WEBHOOK_URL')
    api_key = _cfg('SMS_WEBHOOK_API_KEY')
    payload = {'phone': to_phone, 'to': to_phone, 'message': message}
    headers = {}
    if api_key:
        payload['key'] = api_key
        headers['Authorization'] = f'Bearer {api_key}'
    return _post_json(url, payload, headers, 'SMS gateway')


def send_sms(phone_number, message):
    """Deliver a real WhatsApp or SMS message to `phone_number`."""
    to_phone = to_e164_egypt(phone_number)
    provider = active_sms_provider()
    if provider == 'greenapi':
        return _send_via_greenapi(to_phone, message)
    if provider == 'twilio':
        return _send_via_twilio(to_phone, message)
    if provider == 'httpsms':
        return _send_via_httpsms(to_phone, message)
    if provider == 'smsgate':
        return _send_via_smsgate(to_phone, message)
    if provider == 'smsmisr':
        return _send_via_smsmisr(to_phone, message)
    if provider == 'webhook':
        return _send_via_webhook(to_phone, message)
    raise SMSDeliveryError(
        'WhatsApp / SMS gateway is not configured. Configure Green-API, Twilio, httpSMS, '
        'Android SMSGate, SMSMisr, or SMS_WEBHOOK_URL in src/Backend/.env.',
        user_message=(
            'Phone verification is currently unavailable. '
            'Please sign in with your email and password or contact support.'
        ),
    )
