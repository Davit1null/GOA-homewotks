"""
One-time codes kept in the user's *session* (used for registration email
verification - Level 208 - and for the forgot-password flow - Level 227).

Compared to keeping the raw code in the session this version:
  * stores only a keyed hash of the code,
  * makes the code expire after CODE_LIFETIME seconds,
  * locks the challenge after MAX_ATTEMPTS wrong guesses (stops brute forcing),
  * uses `secrets` (cryptographically secure) instead of `random`.
"""
import secrets
import string
import time

from django.utils.crypto import constant_time_compare, salted_hmac

CODE_LIFETIME = 15 * 60  # seconds
MAX_ATTEMPTS = 5

_ALPHANUMERIC = string.ascii_lowercase + string.digits


def generate_code(length=6, digits_only=False):
    alphabet = string.digits if digits_only else _ALPHANUMERIC
    return ''.join(secrets.choice(alphabet) for _ in range(length))


def _hash(code):
    return salted_hmac('users.verification', str(code).strip().lower()).hexdigest()


def start_challenge(session, key, code, **payload):
    """Remember `code` (hashed) plus any JSON-serialisable payload under session[key]."""
    session[key] = {
        'code_hash': _hash(code),
        'expires': time.time() + CODE_LIFETIME,
        'attempts': 0,
        'payload': payload,
    }
    session.modified = True


def clear_challenge(session, key):
    session.pop(key, None)
    session.modified = True


def check_challenge(session, key, code):
    """
    Returns (ok, reason, payload).
    reason is one of: 'ok', 'missing', 'expired', 'locked', 'wrong'.
    """
    challenge = session.get(key)
    if not challenge:
        return False, 'missing', None

    if time.time() > challenge['expires']:
        clear_challenge(session, key)
        return False, 'expired', None

    if challenge['attempts'] >= MAX_ATTEMPTS:
        clear_challenge(session, key)
        return False, 'locked', None

    if constant_time_compare(challenge['code_hash'], _hash(code or '')):
        return True, 'ok', challenge['payload']

    challenge['attempts'] += 1
    session[key] = challenge
    session.modified = True
    if challenge['attempts'] >= MAX_ATTEMPTS:
        clear_challenge(session, key)
        return False, 'locked', None
    return False, 'wrong', None
