from django.contrib.auth.models import update_last_login
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.helpers.account_status import organization_active
from apps.accounts.helpers.refresh_cookie import token_response
from apps.accounts.models import User
from apps.accounts.serializers import LoginResponseSerializer, LoginSerializer, UserSerializer
from apps.accounts.tokens import issue_tokens
from core.exceptions import AccountInactive, InvalidCredentials, OrganizationInactive


@extend_schema(tags=['Auth'], request=LoginSerializer, responses=LoginResponseSerializer)
class LoginView(APIView):
    """POST /api/auth/login/: email + password -> access token and the user; the refresh token is set as a cookie."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'login'

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        user = User.objects.select_related('role', 'organization').filter(
            email=data['email'].strip().lower()
        ).first()
        if user is None:
            # Hash the password anyway, so an unknown email takes as long as a wrong
            # password and response time does not reveal which accounts exist.
            User().set_password(data['password'])
            raise InvalidCredentials
        if not user.check_password(data['password']):
            raise InvalidCredentials

        # Only checked once the password is right, so these never reveal an account
        # to someone who does not know its password.
        if not user.is_active:
            raise AccountInactive
        if not organization_active(user):
            raise OrganizationInactive

        update_last_login(None, user)
        tokens = issue_tokens(user, remember=data['remember'])
        return token_response(tokens, user=UserSerializer(user).data)
