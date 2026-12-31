from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.edge.authentication import EdgeBoxAuthentication
from apps.edge.permissions import IsEdgeBox
from apps.events.models import Alert, SkippedAlert

MAX_PHOTO_BYTES = 2 * 1024 * 1024
JPEG_START = b'\xff\xd8\xff'


@extend_schema(
    tags=['Edge (called by the AI box)'],
    request={'multipart/form-data': inline_serializer('EdgeAlertPhoto', {'photo': serializers.FileField()})},
    responses=inline_serializer('EdgeAlertPhotoSaved', {'event_id': serializers.UUIDField()}),
)
class EdgeAlertPhotoView(APIView):
    """POST /api/edge/events/<event_id>/photo/: the alert's JPEG (field `photo`, at most 2 MB).

    404 when the alert is not saved yet (the box tries again). Sending it again replaces it.
    The photo of a skipped repeat is accepted but not saved.
    """

    authentication_classes = [EdgeBoxAuthentication]
    permission_classes = [IsEdgeBox]
    parser_classes = [MultiPartParser]

    def post(self, request, event_id):
        if SkippedAlert.objects.filter(event_id=event_id, branch=request.auth.branch).exists():
            return Response({'event_id': event_id})
        alert = get_object_or_404(Alert.objects.select_related('branch'), uuid=event_id, branch=request.auth.branch)
        upload = request.FILES.get('photo')
        if upload is None:
            raise serializers.ValidationError({'photo': 'Send the JPEG in the multipart field "photo".'})
        if upload.size > MAX_PHOTO_BYTES:
            return Response(
                {'message': 'The photo is larger than 2 MB.', 'detail': 'The photo is larger than 2 MB.',
                 'code': 'photo_too_large'},
                status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            )
        if upload.read(3) != JPEG_START:
            raise serializers.ValidationError({'photo': 'Only JPEG photos are accepted.'})
        upload.seek(0)
        if alert.photo:
            alert.photo.delete(save=False)  # same name again, not name_abc123.jpg
        alert.photo.save(f'{alert.uuid}.jpg', upload, save=False)
        alert.save(update_fields=['photo'])
        return Response({'event_id': alert.uuid})
