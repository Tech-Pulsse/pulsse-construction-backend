from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.edge.authentication import EdgeBoxAuthentication
from apps.edge.permissions import IsEdgeBox
from apps.events.helpers.ingest import MAX_BATCH, ingest


@extend_schema(
    tags=['Edge (called by the AI box)'],
    request=inline_serializer('EdgeEventBatch', {'events': serializers.ListField(child=serializers.DictField())}),
    responses=inline_serializer('EdgeEventBatchResult', {
        'accepted': serializers.IntegerField(),
        'duplicates': serializers.IntegerField(),
        'rejected': serializers.ListField(child=serializers.DictField()),
    }),
)
class EdgeEventsView(APIView):
    """POST /api/edge/events/ {"events": [...]}: alerts and people counts from the box, up to 200 at once.

    Safe to send again: an event_id already saved counts as a duplicate. A bad event is
    listed in `rejected` and does not stop the others. Event shapes: docs/EDGE_EVENTS.md.
    """

    authentication_classes = [EdgeBoxAuthentication]
    permission_classes = [IsEdgeBox]

    def post(self, request):
        events = request.data.get('events') if isinstance(request.data, dict) else None
        if not isinstance(events, list) or not 1 <= len(events) <= MAX_BATCH:
            raise serializers.ValidationError({'events': f'Send {{"events": [...]}} with 1 to {MAX_BATCH} events.'})
        return Response(ingest(request.auth, events))
