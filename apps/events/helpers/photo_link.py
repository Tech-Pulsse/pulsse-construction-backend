"""
Signed links for alert photos. An <img> tag cannot send the login header, so the API
hands out the photo address with a token that works for 10 minutes and one alert only.
"""

from django.core import signing
from django.urls import reverse

SALT = 'alert-photo'
MAX_AGE_SECONDS = 10 * 60


def _value(alert):
    return f'{alert.organization_id}:{alert.uuid}'


def photo_url(request, alert):
    if not alert.photo:
        return None
    path = reverse('alert-photo', args=[alert.organization_id, alert.uuid])
    token = signing.TimestampSigner(salt=SALT).sign(_value(alert))
    url = f'{path}?token={token}'
    return request.build_absolute_uri(url) if request is not None else url


def token_matches(token, organization_id, alert_uuid):
    try:
        value = signing.TimestampSigner(salt=SALT).unsign(token, max_age=MAX_AGE_SECONDS)
    except signing.BadSignature:  # also covers an expired link
        return False
    return value == f'{organization_id}:{alert_uuid}'
