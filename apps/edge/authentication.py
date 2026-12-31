"""
AI box authentication: `Authorization: Bearer box_...`.

Only the edge endpoints (/api/edge/...) use it. A box token sent anywhere else
is refused, and a user's JWT is refused on the edge endpoints.
"""

from datetime import timedelta

from django.utils import timezone
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied

from .models import TOKEN_PREFIX, EdgeBox, hash_token

# A box calls every few seconds; record "last seen" at most once a minute.
LAST_SEEN_EVERY = timedelta(minutes=1)


class EdgeBoxPrincipal:
    """Stands in for request.user when an AI box calls. Not a person: no roles, no permissions."""

    is_authenticated = True
    is_anonymous = False
    is_active = True
    is_staff = False
    is_superuser = False
    is_edge_box = True

    def __init__(self, box):
        self.box = box
        self.pk = self.id = f'box:{box.uuid}'
        self.organization_id = box.branch.organization_id

    def has_permission_code(self, code):
        return False

    def __str__(self):
        return f'AI box {self.box}'


class EdgeBoxAuthentication(BaseAuthentication):
    keyword = b'bearer'

    def authenticate(self, request):
        parts = get_authorization_header(request).split()
        if len(parts) != 2 or parts[0].lower() != self.keyword:
            return None
        try:
            raw_token = parts[1].decode()
        except UnicodeError:
            raise AuthenticationFailed('Invalid AI box token.', code='box_token_invalid')
        if not raw_token.startswith(TOKEN_PREFIX):
            raise AuthenticationFailed('This endpoint needs an AI box token.', code='box_token_invalid')

        box = (
            EdgeBox.objects.select_related('branch__organization')
            .filter(token_hash=hash_token(raw_token))
            .first()
        )
        if box is None:
            raise AuthenticationFailed('Invalid AI box token.', code='box_token_invalid')
        if not (box.is_active and box.branch.is_active and box.branch.organization.is_active):
            # 403, not 401: the token is right, so the box should stop, not retry with another one.
            raise PermissionDenied('This AI box, its site or its organization is inactive.', code='box_inactive')

        now = timezone.now()
        if box.last_seen_at is None or now - box.last_seen_at > LAST_SEEN_EVERY:
            EdgeBox.objects.filter(pk=box.pk).update(last_seen_at=now)
            box.last_seen_at = now
        return EdgeBoxPrincipal(box), box

    def authenticate_header(self, request):
        return 'Bearer'
