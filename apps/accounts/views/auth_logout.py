from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.helpers.refresh_cookie import clear_refresh_cookie, read_refresh_cookie
from apps.accounts.tokens import RefreshTokenReused, blacklist_once
from core.responses import MessageSerializer, message_response


@extend_schema(tags=['Auth'], request=None, responses=MessageSerializer)
class LogoutView(APIView):
    """POST /api/auth/logout/: blacklist the refresh token and delete its cookie."""

    # The refresh token itself is the proof, so logout still works after the
    # access token has expired.
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        try:
            blacklist_once(RefreshToken(read_refresh_cookie(request)))
        except (TokenError, RefreshTokenReused):
            # Already expired or already logged out: the session is over either way.
            pass
        return clear_refresh_cookie(message_response('Logged out.'))
