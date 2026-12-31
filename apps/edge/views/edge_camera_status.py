from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cameras.models import Camera
from apps.cameras.serializers import StreamStatusSerializer
from apps.edge.authentication import EdgeBoxAuthentication
from apps.edge.permissions import IsEdgeBox


@extend_schema(tags=['Edge (called by the AI box)'], request=StreamStatusSerializer, responses=StreamStatusSerializer)
class EdgeCameraStatusView(APIView):
    """POST /api/edge/cameras/<uuid>/status/: the box reports a camera's stream state.

    Only cameras of the box's own site; any other uuid is 404.
    """

    authentication_classes = [EdgeBoxAuthentication]
    permission_classes = [IsEdgeBox]

    def post(self, request, uuid):
        camera = get_object_or_404(Camera, uuid=uuid, branch=request.auth.branch)
        serializer = StreamStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        camera.stream_status = serializer.validated_data['stream_status']
        camera.stream_status_at = timezone.now()
        camera.save(update_fields=['stream_status', 'stream_status_at', 'updated_at'])
        return Response({'stream_status': camera.stream_status})
