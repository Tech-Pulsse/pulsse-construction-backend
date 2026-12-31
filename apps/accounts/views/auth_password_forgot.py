from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.helpers.account_status import organization_active
from apps.accounts.helpers.password_reset import send_password_reset_email
from apps.accounts.models import User
from apps.accounts.serializers import ForgotPasswordSerializer
from core.responses import MessageSerializer, message_response

FORGOT_MESSAGE = 'If an account exists for this email, we have sent a link to reset the password.'


@extend_schema(tags=['Auth'], request=ForgotPasswordSerializer, responses=MessageSerializer)
class ForgotPasswordView(APIView):
    """POST /api/auth/password/forgot/: email a reset link.

    Answers the same 200 whether or not the email has an account.
    """

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'password_forgot'

    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = User.objects.select_related('organization').filter(
            email=serializer.validated_data['email'].strip().lower(),
            is_active=True,
        ).first()
        if user is not None and organization_active(user):
            send_password_reset_email(user)
        return message_response(FORGOT_MESSAGE)
