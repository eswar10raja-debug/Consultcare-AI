# backend/services/otp_service.py
# One-time passwords for patient registration.
#
# IMPORTANT: no SMS provider is connected in this project.
#   OTP_DELIVERY=console  -> the OTP is printed in the server console (development only).
#   In production (APP_ENV=production) console delivery is refused, because real
#   patients would never receive a code. To go live, add an SMS provider
#   (for example Twilio or MSG91) inside deliver_otp().

import hashlib
import hmac
import secrets

from flask import current_app

from backend.utils.validation import ApiError


def generate_otp():
    """6-digit code from a cryptographically secure generator."""
    return f"{secrets.randbelow(900000) + 100000}"


def hash_otp(phone, otp):
    key = current_app.config['SECRET_KEY'].encode()
    return hmac.new(key, f'{phone}:{otp}'.encode(), hashlib.sha256).hexdigest()


def verify_hash(phone, otp, expected_hash):
    return hmac.compare_digest(hash_otp(phone, otp), expected_hash)


def deliver_otp(phone, otp):
    """Send the OTP. Returns a short message that is safe to show the user."""
    mode = current_app.config['OTP_DELIVERY']
    if mode == 'console':
        if current_app.config.get('IS_PRODUCTION'):
            raise ApiError(
                'OTP delivery is not configured on this server. '
                'Please contact the administrator.', 503)
        print(f'\n[OTP - DEVELOPMENT ONLY] Code for {phone}: {otp}\n', flush=True)
        return 'OTP generated. Development mode: check the server console for the code.'
    raise ApiError(f"OTP delivery method '{mode}' is not supported yet", 503)
