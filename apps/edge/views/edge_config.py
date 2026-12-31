from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.edge.authentication import EdgeBoxAuthentication
from apps.edge.helpers.config import build_config
from apps.edge.permissions import IsEdgeBox


@extend_schema(
    tags=['Edge (called by the AI box)'],
    parameters=[OpenApiParameter('version', OpenApiTypes.INT, description='The version the box already has')],
    responses={200: OpenApiTypes.OBJECT},
)
class EdgeConfigView(APIView):
    """GET /api/edge/config/?version=42: the site's full config, or {"changed": false} when the box has it.

    The box asks every few seconds. The answer is the full config when `version` is missing or
    differs from the site's config_version. Shape: apps/edge/helpers/config.py.
    """

    authentication_classes = [EdgeBoxAuthentication]
    permission_classes = [IsEdgeBox]

    def get(self, request):
        box = request.auth
        version = box.branch.config_version
        if request.query_params.get('version') == str(version):
            return Response({'changed': False, 'version': version})
        return Response(build_config(box))
