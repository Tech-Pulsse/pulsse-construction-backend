from django.db.models import Prefetch
from drf_spectacular.utils import extend_schema
from rest_framework.generics import ListAPIView

from apps.cameras.models import Camera, Zone
from apps.cameras.serializers import EdgeCameraSerializer
from apps.edge.authentication import EdgeBoxAuthentication
from apps.edge.permissions import IsEdgeBox


@extend_schema(tags=['Edge (called by the AI box)'])
class EdgeCameraListView(ListAPIView):
    """GET /api/edge/cameras/: the active cameras of the box's site, with stream address and active zones.

    Not paged: a site has a handful of cameras.
    """

    authentication_classes = [EdgeBoxAuthentication]
    permission_classes = [IsEdgeBox]
    serializer_class = EdgeCameraSerializer
    pagination_class = None

    def get_queryset(self):
        return (
            Camera.objects.filter(branch=self.request.auth.branch, is_active=True)
            .select_related('section')
            .prefetch_related(Prefetch('zones', Zone.objects.filter(is_active=True), to_attr='active_zones'))
            .order_by('name')
        )
