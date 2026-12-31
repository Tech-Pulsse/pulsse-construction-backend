from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.edge.authentication import EdgeBoxAuthentication
from apps.edge.permissions import IsEdgeBox


@extend_schema(
    tags=['Edge (called by the AI box)'],
    responses=inline_serializer('EdgeMe', {
        'box_uuid': serializers.UUIDField(),
        'box_name': serializers.CharField(),
        'organization_id': serializers.CharField(),
        'location_id': serializers.UUIDField(),
        'location_name': serializers.CharField(),
        'time_zone': serializers.CharField(),
    }),
)
class EdgeMeView(APIView):
    """GET /api/edge/me/: which box, organization and site this token belongs to.

    The box can call it at start-up to check its .env (ORGANIZATION_ID, LOCATION_ID).
    """

    authentication_classes = [EdgeBoxAuthentication]
    permission_classes = [IsEdgeBox]

    def get(self, request):
        box = request.auth
        branch = box.branch
        return Response({
            'box_uuid': box.uuid,
            'box_name': box.name,
            'organization_id': str(branch.organization_id),
            'location_id': branch.uuid,
            'location_name': branch.name,
            'time_zone': branch.time_zone or branch.organization.time_zone,
        })
