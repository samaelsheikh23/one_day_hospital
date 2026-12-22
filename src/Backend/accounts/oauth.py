"""Real OAuth verification helpers for Google Sign-In and Sign in with Apple."""

import json
import time
import urllib.error
import urllib.parse
import urllib.request

import jwt
from django.conf import settings
from jwt.algorithms import has_crypto

GOOGLE_TOKEN_ENDPOINT = 'https://oauth2.googleapis.com/token'
GOOGLE_TOKENINFO_ENDPOINT = 'https://oauth2.googleapis.com/tokeninfo'
GOOGLE_USERINFO_ENDPOINT = 'https://www.googleapis.com/oauth2/v3/userinfo'
GOOGLE_ISSUERS = {'accounts.google.com', 'https://accounts.google.com'}

APPLE_JWKS_URL = 'https://appleid.apple.com/auth/keys'
APPLE_ISSUER = 'https://appleid.apple.com'

_apple_jwk_client = None


class OAuthError(Exception):
    """Raised when an external OAuth provider is unconfigured or rejects a token."""

    def __init__(self, message, user_message=None):
        super().__init__(message)
        self.user_message = user_message or message


def _http_json(url, *, data=None, headers=None, timeout=10):
    req_headers = {'Accept': 'application/json', **(headers or {})}
    body = None
    if data is not None:
        body = urllib.parse.urlencode(data).encode('utf-8')
        req_headers.setdefault('Content-Type', 'application/x-www-form-urlencoded')
    req = urllib.request.Request(url, data=body, headers=req_headers, method='POST' if body else 'GET')
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode('utf-8', errors='replace')
        try:
            err_json = json.loads(raw)
        except ValueError, RecursionError:
            err_json = {}
        msg = err_json.get('error_description') or err_json.get('error') or f'HTTP {exc.code}'
        raise OAuthError(
            f'OAuth provider error: {msg}', 'Google/Apple sign-in verification failed. Please try again.'
        )
    except urllib.error.URLError as exc:
        raise OAuthError(
            f'OAuth network error: {exc.reason}',
            'Could not reach the authentication provider. Please check your internet connection and try again.',
        )


def _is_truthy(val):
    if isinstance(val, bool):
        return val
    return str(val or '').strip().lower() in ('true', '1', 'yes')


def _google_userinfo_from_access_token(access_token, expected_client_id):
    token_info = _http_json(f'{GOOGLE_TOKENINFO_ENDPOINT}?access_token={urllib.parse.quote(access_token)}')
    token_audiences = {
        (token_info.get('aud') or '').strip(),
        (token_info.get('azp') or '').strip(),
    } - {''}
    if expected_client_id and expected_client_id not in token_audiences:
        raise OAuthError('Google access token audience mismatch.', 'Invalid Google sign-in token.')
    if token_info.get('exp') and int(token_info['exp']) <= int(time.time()):
        raise OAuthError('Google access token expired.', 'Google sign-in session expired. Please try again.')
    if token_info.get('expires_in') is not None and int(token_info['expires_in']) <= 0:
        raise OAuthError('Google access token expired.', 'Google sign-in session expired. Please try again.')

    profile = _http_json(
        GOOGLE_USERINFO_ENDPOINT,
        headers={'Authorization': f'Bearer {access_token}'},
    )
    sub = (profile.get('sub') or token_info.get('sub') or '').strip()
    email = (profile.get('email') or token_info.get('email') or '').strip().lower()
    verified = profile.get('email_verified', token_info.get('email_verified'))
    if not sub or not email:
        raise OAuthError(
            'Google profile missing sub or email.', 'Your Google account did not share an email address.'
        )
    if not _is_truthy(verified):
        raise OAuthError(
            'Google email is not verified.', 'Please verify your Google email address before signing in.'
        )
    full_name = (
        profile.get('name')
        or f'{profile.get("given_name", "")} {profile.get("family_name", "")}'.strip()
        or email.split('@')[0]
    )
    return {
        'provider': 'google',
        'sub': sub,
        'email': email,
        'full_name': full_name.strip(),
        'email_verified': True,
    }


def _google_userinfo_from_id_token(id_token, expected_client_id):
    info = _http_json(f'{GOOGLE_TOKENINFO_ENDPOINT}?id_token={urllib.parse.quote(id_token)}')
    iss = (info.get('iss') or '').strip()
    if iss not in GOOGLE_ISSUERS:
        raise OAuthError('Invalid Google token issuer.', 'Invalid Google sign-in token.')
    aud = (info.get('aud') or '').strip()
    if expected_client_id and aud != expected_client_id:
        raise OAuthError('Google ID token audience mismatch.', 'Invalid Google sign-in token.')
    if info.get('exp') and int(info['exp']) <= int(time.time()):
        raise OAuthError('Google ID token expired.', 'Google sign-in session expired. Please try again.')
    if not _is_truthy(info.get('email_verified')):
        raise OAuthError(
            'Google email not verified.', 'Please verify your Google email address before signing in.'
        )
    sub = (info.get('sub') or '').strip()
    email = (info.get('email') or '').strip().lower()
    if not sub or not email:
        raise OAuthError(
            'Google ID token missing sub or email.', 'Your Google account did not share an email address.'
        )
    full_name = (
        info.get('name')
        or f'{info.get("given_name", "")} {info.get("family_name", "")}'.strip()
        or email.split('@')[0]
    )
    return {
        'provider': 'google',
        'sub': sub,
        'email': email,
        'full_name': full_name.strip(),
        'email_verified': True,
    }


def verify_google_credentials(*, id_token='', access_token='', code='', redirect_uri=''):
    """Verify a Google ID token, access token, or OAuth2 authorization code against Google."""
    client_id = getattr(settings, 'GOOGLE_CLIENT_ID', '').strip()
    client_secret = getattr(settings, 'GOOGLE_CLIENT_SECRET', '').strip()
    if not client_id:
        raise OAuthError(
            'GOOGLE_CLIENT_ID is not configured in src/Backend/.env.',
            'Google sign-in is temporarily unavailable. Please use another sign-in method.',
        )

    if code:
        if not client_secret:
            raise OAuthError(
                'GOOGLE_CLIENT_SECRET is required for authorization code exchange.',
                'Google sign-in is temporarily unavailable. Please use another sign-in method.',
            )
        token_payload = _http_json(
            GOOGLE_TOKEN_ENDPOINT,
            data={
                'code': code,
                'client_id': client_id,
                'client_secret': client_secret,
                'redirect_uri': redirect_uri or 'postmessage',
                'grant_type': 'authorization_code',
            },
        )
        id_token = (token_payload.get('id_token') or '').strip()
        access_token = (token_payload.get('access_token') or '').strip()

    if id_token:
        return _google_userinfo_from_id_token(id_token, client_id)
    if access_token:
        return _google_userinfo_from_access_token(access_token, client_id)

    raise OAuthError('Missing Google credential.', 'No Google token or authorization code was provided.')


def verify_apple_credentials(*, id_token='', full_name=''):
    """Verify a Sign in with Apple identity token against Apple's public JWKS keys."""
    global _apple_jwk_client
    client_id = getattr(settings, 'APPLE_CLIENT_ID', '').strip()
    if not client_id:
        raise OAuthError(
            'APPLE_CLIENT_ID is not configured in src/Backend/.env.',
            'Apple Sign-In is not configured on the server yet. Set APPLE_CLIENT_ID in src/Backend/.env.',
        )
    if not id_token:
        raise OAuthError('Missing Apple identity token.', 'No Apple identity token was provided.')
    if not has_crypto:
        raise OAuthError(
            'cryptography package is required to verify Apple RS256 ID tokens.',
            'Apple Sign-In requires the cryptography package on the server.',
        )
    if _apple_jwk_client is None:
        _apple_jwk_client = jwt.PyJWKClient(APPLE_JWKS_URL)
    try:
        signing_key = _apple_jwk_client.get_signing_key_from_jwt(id_token)
        claims = jwt.decode(
            id_token,
            signing_key.key,
            algorithms=['RS256'],
            audience=client_id,
            issuer=APPLE_ISSUER,
        )
    except jwt.PyJWTError as exc:
        raise OAuthError(f'Apple token invalid: {exc}', 'Invalid or expired Apple Sign-In token.')

    sub = (claims.get('sub') or '').strip()
    email = (claims.get('email') or '').strip().lower()
    if not sub or not email:
        raise OAuthError(
            'Apple token missing sub or email.', 'Your Apple account did not share an email address.'
        )
    if 'email_verified' in claims and not _is_truthy(claims.get('email_verified')):
        raise OAuthError(
            'Apple email is not verified.', 'Please verify your Apple email address before signing in.'
        )

    return {
        'provider': 'apple',
        'sub': sub,
        'email': email,
        'full_name': (full_name or '').strip() or email.split('@')[0],
        'email_verified': True,
    }
