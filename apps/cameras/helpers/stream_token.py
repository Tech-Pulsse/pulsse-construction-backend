"""
Short-lived tokens for watching one camera's live video.

The frontend gets one from the API and hands it to the streaming server, which
checks the signature with STREAM_TOKEN_SIGNING_KEY. Raising the camera's
`stream_token_version` ("rotate") makes every older token fail `decode_stream_token`.
"""

from datetime import timedelta

import jwt
from django.conf import settings
from django.utils import timezone

ALGORITHM = 'HS256'
TOKEN_TYPE = 'stream_access'
MIN_MINUTES, MAX_MINUTES = 1, 24 * 60


def playback_url(camera):
    """The player address for this camera, or None when STREAM_PLAYBACK_URL_TEMPLATE is blank."""
    template = settings.STREAM_PLAYBACK_URL_TEMPLATE
    if not template:
        return None
    return template.format(organization_id=camera.branch.organization_id, stream_id=camera.stream_id)


def make_stream_token(camera, user, minutes=None):
    """Return (token, lifetime in seconds) for this camera and user."""
    minutes = settings.STREAM_TOKEN_MINUTES if minutes is None else minutes
    minutes = max(MIN_MINUTES, min(MAX_MINUTES, minutes))
    now = timezone.now()
    payload = {
        'type': TOKEN_TYPE,
        'stream_id': str(camera.stream_id),
        'organization_id': camera.branch.organization_id,
        'user_id': user.pk,
        'token_version': camera.stream_token_version,
        'iat': now,
        'exp': now + timedelta(minutes=minutes),
    }
    return jwt.encode(payload, settings.STREAM_TOKEN_SIGNING_KEY, algorithm=ALGORITHM), minutes * 60


def decode_stream_token(token, camera):
    """The token's payload if it is valid and current for `camera`, else None."""
    try:
        payload = jwt.decode(token, settings.STREAM_TOKEN_SIGNING_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return None
    if (
        payload.get('type') != TOKEN_TYPE
        or payload.get('stream_id') != str(camera.stream_id)
        or payload.get('token_version') != camera.stream_token_version
    ):
        return None
    return payload
