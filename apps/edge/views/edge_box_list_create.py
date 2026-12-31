from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import status
from rest_framework.generics import ListCreateAPIView
from rest_framework.response import Response

from apps.edge.models import EdgeBox
from apps.edge.serializers import EdgeBoxSerializer, EdgeBoxWithTokenSerializer, box_env
from apps.organizations.helpers.scoped_view import OrganizationScopedMixin
from core.permissions import HasPermission


@extend_schema(tags=['AI boxes'])
@extend_schema_view(
    get=extend_schema(parameters=[
        OpenApiParameter('branch', OpenApiTypes.UUID, description="Only this branch's boxes"),
    ]),
    post=extend_schema(request=EdgeBoxSerializer, responses={201: EdgeBoxWithTokenSerializer}),
)
class EdgeBoxListCreateView(OrganizationScopedMixin, ListCreateAPIView):
    """GET: the organization's AI boxes. POST: add a box; the answer holds its token, shown only this once."""

    permission_classes = [HasPermission.per_method(GET='site::List', POST='site::Update')]
    organization_lookup = 'branch__organization'
    serializer_class = EdgeBoxSerializer
    queryset = EdgeBox.objects.select_related('branch')

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.query_params.get('branch'):
            queryset = queryset.filter(branch__uuid=self.request.query_params['branch'])
        return queryset

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        box = EdgeBox()
        raw_token = box.set_new_token()
        user = request.user if getattr(request.user, 'pk', None) else None
        box = serializer.save(token_hash=box.token_hash, token_prefix=box.token_prefix, created_by=user)
        data = {**self.get_serializer(box).data, 'token': raw_token, 'box_env': box_env(box, raw_token, request)}
        return Response(data, status=status.HTTP_201_CREATED)
