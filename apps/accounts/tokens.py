"""
Issuing and rotating the access / refresh token pair.

"Remember me" is stored as a claim on the refresh token. It decides how long the
refresh token lives (settings.REMEMBER_ME_REFRESH_LIFETIME vs the normal
REFRESH_TOKEN_LIFETIME) and is carried over every time the token is rotated, so a
remembered session stays remembered.

Each refresh token works once: rotating it blacklists the old one. Presenting an
already-used token is refused, which stops a stolen token from being replayed
after the real owner has used it.
"""

from django.conf import settings
from django.db import IntegrityError, transaction
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.utils import datetime_from_epoch, get_md5_hash_password

REMEMBER_CLAIM = 'remember'


class RefreshTokenReused(Exception):
    """The refresh token was already used (or logged out)."""


def refresh_lifetime(remember: bool):
    if remember:
        return settings.REMEMBER_ME_REFRESH_LIFETIME
    return api_settings.REFRESH_TOKEN_LIFETIME


def issue_tokens(user, remember: bool) -> dict:
    """A fresh access + refresh pair for `user`."""
    # Not RefreshToken.for_user(): it records the token in the outstanding list before
    # we can add our claim and lifetime, so the stored copy would be stale. Set the same
    # claims it would, finish the token, then record it ourselves.
    refresh = RefreshToken()
    refresh[api_settings.USER_ID_CLAIM] = str(getattr(user, api_settings.USER_ID_FIELD))
    if api_settings.CHECK_REVOKE_TOKEN:
        # A hash of the password: changing the password makes this token invalid.
        refresh[api_settings.REVOKE_TOKEN_CLAIM] = get_md5_hash_password(user.password)
    refresh[REMEMBER_CLAIM] = bool(remember)
    refresh.set_exp(lifetime=refresh_lifetime(remember))

    OutstandingToken.objects.create(
        user=user,
        jti=refresh[api_settings.JTI_CLAIM],
        token=str(refresh),
        created_at=refresh.current_time,
        expires_at=datetime_from_epoch(refresh['exp']),
    )

    access = refresh.access_token
    return {
        'access': str(access),
        'refresh': str(refresh),
        'access_expires_at': datetime_from_epoch(access['exp']).isoformat(),
        'refresh_expires_at': datetime_from_epoch(refresh['exp']).isoformat(),
        'remember': bool(remember),
    }


def blacklist_once(refresh: RefreshToken) -> None:
    """Blacklist `refresh`. Raises RefreshTokenReused if it was already blacklisted.

    The blacklist row is unique per token, so of two requests racing with the same
    token only one can create it; the other is told the token was already used.
    """
    outstanding, _ = OutstandingToken.objects.get_or_create(
        jti=refresh[api_settings.JTI_CLAIM],
        defaults={
            'token': str(refresh),
            'created_at': refresh.current_time,
            'expires_at': datetime_from_epoch(refresh['exp']),
        },
    )
    try:
        with transaction.atomic():
            _, created = BlacklistedToken.objects.get_or_create(token=outstanding)
    except IntegrityError:
        created = False
    if not created:
        raise RefreshTokenReused
