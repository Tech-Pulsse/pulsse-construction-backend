from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.utils import get_md5_hash_password

from apps.accounts.helpers.account_status import organization_active
from apps.accounts.helpers.refresh_cookie import read_refresh_cookie, token_response
from apps.accounts.models import User
from apps.accounts.serializers import AccessTokenSerializer
from apps.accounts.tokens import REMEMBER_CLAIM, RefreshTokenReused, blacklist_once, issue_tokens
from core.exceptions import SessionExpired


@extend_schema(tags=['Auth'], request=None, responses=AccessTokenSerializer)
class RefreshView(APIView):
    """POST /api/auth/token/refresh/: spend the refresh cookie for a new access token and cookie."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        try:
            # Checks signature, expiry, token type and the blacklist.
            old = RefreshToken(read_refresh_cookie(request))
        except TokenError:
            raise SessionExpired

        user = User.objects.select_related('organization').filter(
            **{api_settings.USER_ID_FIELD: old.get(api_settings.USER_ID_CLAIM)},
            is_active=True,
        ).first()
        if user is None or not organization_active(user):
            raise SessionExpired

        # The password changed since this token was issued: sign this device out.
        if old.get(api_settings.REVOKE_TOKEN_CLAIM) != get_md5_hash_password(user.password):
            raise SessionExpired

        try:
            blacklist_once(old)
        except RefreshTokenReused:
            raise SessionExpired

        return token_response(issue_tokens(user, remember=bool(old.get(REMEMBER_CLAIM, False))))
