from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.serializers import UserSerializer


@extend_schema(tags=['Auth'], responses=UserSerializer)
class MeView(APIView):
    """GET /api/auth/me/: the signed-in user.

    Uses the defaults: ActiveJWTAuthentication + IsAuthenticated.
    """

    def get(self, request):
        return Response(UserSerializer(request.user).data)
