from django.db.models import F
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.generics import GenericAPIView
from rest_framework.response import Response

from apps.cameras.helpers.stream_token import make_stream_token, playback_url
from apps.cameras.models import Camera
from apps.cameras.serializers import (
    StreamTokenRequestSerializer,
    StreamTokenRotatedSerializer,
    StreamTokenSerializer,
)
from apps.organizations.helpers.scoped_view import OrganizationScopedMixin
from core.exceptions import Conflict
from core.permissions import HasPermission


class CameraActionMixin(OrganizationScopedMixin):
    organization_lookup = 'branch__organization'
    queryset = Camera.objects.select_related('branch')


@extend_schema(tags=['Cameras'], request=StreamTokenRequestSerializer, responses=StreamTokenSerializer)
class CameraStreamTokenView(CameraActionMixin, GenericAPIView):
    """POST: a short-lived token to watch this camera's live video on the streaming server."""

    permission_classes = [HasPermission.require('camera::Read')]
    serializer_class = StreamTokenRequestSerializer

    def post(self, request, *args, **kwargs):
        camera = self.get_object()
        if not camera.is_active:
            raise Conflict('This camera is turned off.')
        if not camera.stream_url:
            raise Conflict('This camera has no stream address yet.')
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token, seconds = make_stream_token(camera, request.user, serializer.validated_data.get('expires_in_minutes'))
        return Response({
            'stream_id': camera.stream_id,
            'access_token': token,
            'expires_in': seconds,
            'token_version': camera.stream_token_version,
            'playback_url': playback_url(camera),
        })


@extend_schema(tags=['Cameras'], request=None, responses=StreamTokenRotatedSerializer)
class CameraRotateStreamTokenView(CameraActionMixin, GenericAPIView):
    """POST: make every stream token given out for this camera stop working."""

    permission_classes = [HasPermission.require('camera::Update')]
    serializer_class = StreamTokenRotatedSerializer

    def post(self, request, *args, **kwargs):
        camera = self.get_object()
        # F(): two rotations at once still raise the version twice.
        Camera.objects.filter(pk=camera.pk).update(
            stream_token_version=F('stream_token_version') + 1,
            stream_token_rotated_at=timezone.now(),
            updated_at=timezone.now(),
        )
        camera.refresh_from_db(fields=['stream_token_version', 'stream_token_rotated_at'])
        return Response({
            'stream_token_version': camera.stream_token_version,
            'stream_token_rotated_at': camera.stream_token_rotated_at,
        })
