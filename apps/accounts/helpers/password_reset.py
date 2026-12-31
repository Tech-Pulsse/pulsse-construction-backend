"""Emailing the password reset link."""

import logging

from django.conf import settings
from django.core.mail import send_mail

from apps.accounts.models import PasswordResetToken

logger = logging.getLogger(__name__)


def send_password_reset_email(user):
    """Issue a reset token for `user` and email them the link.

    Never raises: a failed send is logged, so the endpoint can answer the same
    200 either way and not reveal that the account exists.
    """
    token = PasswordResetToken.issue(user)
    link = f'{settings.FRONTEND_URL}{settings.PASSWORD_RESET_PATH}?token={token}'
    minutes = int(settings.PASSWORD_RESET_TOKEN_LIFETIME.total_seconds() // 60)
    try:
        send_mail(
            subject='Reset your Pulsse password',
            message=(
                f'Hello {user.get_full_name() or user.email},\n\n'
                f'We received a request to reset your password. Open this link to choose a new one:\n\n'
                f'{link}\n\n'
                f'The link works once and expires in {minutes} minutes.\n'
                f'If you did not ask for this, you can ignore this email; your password stays the same.\n'
            ),
            from_email=None,  # DEFAULT_FROM_EMAIL
            recipient_list=[user.email],
        )
    except Exception:
        logger.exception('Could not send the password reset email to user %s', user.pk)
