"""Gateway behavior at the transport boundary. No network access is needed."""

import json
from unittest.mock import create_autospec, patch
from urllib.parse import parse_qs

from django.test import SimpleTestCase, override_settings
from rest_framework.test import APIClient

from core.testing import BaseAPITestCase

from . import sms

# A developer's environment must never choose a provider for a test.
PROVIDERS = {
    'greenapi': {'GREENAPI_ID_INSTANCE': '123', 'GREENAPI_API_TOKEN': 'example'},
    'twilio': {
        'TWILIO_ACCOUNT_SID': 'sid',
        'TWILIO_AUTH_TOKEN': 'example',
        'TWILIO_FROM_NUMBER': '+12025550123',
    },
    'httpsms': {'HTTPSMS_API_KEY': 'example', 'HTTPSMS_FROM_NUMBER': '01000000001'},
    'smsgate': {'SMSGATE_USERNAME': 'test', 'SMSGATE_PASSWORD': 'example'},
    'smsmisr': {'SMSMISR_USERNAME': 'test', 'SMSMISR_PASSWORD': 'example', 'SMSMISR_SENDER': 'Hospital'},
    'webhook': {'SMS_WEBHOOK_URL': 'https://example.org/sms'},
}
DISABLED = {key: '' for config in PROVIDERS.values() for key in config}


@override_settings(**DISABLED, HTTPSMS_FALLBACK_FROM_NUMBER='', SMS_WEBHOOK_API_KEY='')
class GatewayTests(SimpleTestCase):
    def test_sender_only_needs_an_injected_gateway(self):
        gateway = create_autospec(sms.MessageGateway, instance=True)
        sender = sms.MessageSender(gateway)
        self.assertIs(sender.send('010 0000 0002', 'hello'), gateway.send.return_value)
        gateway.send.assert_called_once_with('+201000000002', 'hello')

    def test_provider_order_and_message_formats(self):
        phone = '+201000000002'
        for index, provider in enumerate(PROVIDERS):
            # All lower priority gateways are also configured.
            config = {k: v for values in list(PROVIDERS.values())[index:] for k, v in values.items()}
            with (
                self.subTest(provider=provider),
                self.settings(**config),
                patch('urllib.request.urlopen') as http,
            ):
                http.return_value.__enter__.return_value.read.return_value = b'{"sid":"accepted"}'
                self.assertEqual(sms.active_sms_provider(), provider)
                self.assertEqual(sms.delivery_channel(), 'whatsapp' if provider == 'greenapi' else 'sms')
                result = sms.send_sms('01000000002', 'hello')
                http.assert_called_once()
                self.assertEqual(http.call_args.kwargs['timeout'], 15)
                data = http.call_args.args[0].data
                if provider == 'twilio':
                    form = parse_qs(data.decode())
                    self.assertEqual((form['To'], form['Body']), ([phone], ['hello']))
                    self.assertEqual(result, 'accepted')
                else:
                    payload = json.loads(data)
                    expected = {
                        'greenapi': ('chatId', '201000000002@c.us'),
                        'httpsms': ('to', phone),
                        'smsgate': ('phoneNumbers', [phone]),
                        'smsmisr': ('mobile', '201000000002'),
                        'webhook': ('phone', phone),
                    }
                    key, value = expected[provider]
                    self.assertEqual(payload[key], value)
                    self.assertEqual(payload['content' if provider == 'httpsms' else 'message'], 'hello')
                    self.assertEqual(result, {'sid': 'accepted'})

    @patch('urllib.request.urlopen')
    def test_incomplete_configuration_does_not_send(self, http):
        with self.settings(TWILIO_ACCOUNT_SID='partial'):
            self.assertFalse(sms.is_sms_configured())
            with self.assertRaises(sms.SMSDeliveryError):
                sms.send_sms('01000000002', 'hello')
        http.assert_not_called()

    @override_settings(**PROVIDERS['httpsms'])
    def test_httpsms_sender_order_and_final_error(self):
        primary, backup = '+201000000001', '+201000000003'
        for target, fallback, expected in [
            ('01000000002', backup, [primary, backup]),
            (primary, backup, [backup, primary]),
            (primary, primary, [primary]),
            (primary, '', [primary]),
        ]:
            with (
                self.subTest(target=target, fallback=fallback),
                self.settings(HTTPSMS_FALLBACK_FROM_NUMBER=fallback),
            ):
                failures = [sms.SMSDeliveryError(number) for number in expected]
                with (
                    patch('accounts.sms._post_json', side_effect=failures) as send,
                    self.assertRaises(sms.SMSDeliveryError) as caught,
                ):
                    sms.send_sms(target, 'hello')
                self.assertIs(caught.exception, failures[-1])
                self.assertEqual([call.args[1]['from'] for call in send.call_args_list], expected)


@override_settings(TESTING=False, **DISABLED)
class GatewayLoginTests(BaseAPITestCase):
    @override_settings(**PROVIDERS['greenapi'], **PROVIDERS['webhook'])
    def test_login_uses_the_same_gateway_for_delivery_and_response(self):
        with (
            patch.object(sms.GatewayFactory, 'create', wraps=sms.GatewayFactory.create) as create,
            patch('urllib.request.urlopen') as http,
        ):
            http.return_value.__enter__.return_value.read.return_value = b'{"idMessage":"accepted"}'
            response = APIClient().post(
                '/api/accounts/login-otp/request/',
                {'phone_number': '01012345678', 'portal': 'patient'},
                format='json',
            )
        self.assertEqual(response.status_code, 200, response.data)
        create.assert_called_once_with()
        http.assert_called_once()
        self.assertEqual(response.data['channel'], 'whatsapp')
        payload = json.loads(http.call_args.args[0].data)
        self.assertEqual(payload['chatId'], '201012345678@c.us')
        self.assertIn('login verification code', payload['message'])

    def test_missing_gateway_is_selected_once_and_invalidates_the_code(self):
        with (
            patch.object(sms.GatewayFactory, 'create', wraps=sms.GatewayFactory.create) as create,
            patch('urllib.request.urlopen') as http,
            self.assertLogs('accounts.views', level='WARNING'),
        ):
            response = APIClient().post(
                '/api/accounts/login-otp/request/',
                {
                    'phone_number': '01012345678',
                    'portal': 'patient',
                },
                format='json',
            )
        self.assertEqual(response.status_code, 400)
        self.assertIn('unavailable', response.data['detail'])
        self.assertIsNotNone(self.patient_user.phone_otps.get().used_at)
        create.assert_called_once_with()
        http.assert_not_called()
