from django.shortcuts import get_object_or_404

from apps.cameras.models import Camera, Zone
from apps.cameras.serializers import ZoneSerializer
from apps.organizations.helpers.scoped_view import OrganizationScopedMixin


class CameraZoneMixin(OrganizationScopedMixin):
    """Zones of the camera in the URL. A camera of another organization answers 404."""

    organization_lookup = 'camera__branch__organization'
    serializer_class = ZoneSerializer
    queryset = Zone.objects.all()

    def get_camera(self):
        if not hasattr(self, '_camera'):
            self._camera = get_object_or_404(
                Camera, uuid=self.kwargs['camera_uuid'], branch__organization=self.get_organization(),
            )
        return self._camera

    def get_queryset(self):
        return super().get_queryset().filter(camera=self.get_camera())

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if 'camera_uuid' in self.kwargs:  # absent when the API docs inspect the view
            context['camera'] = self.get_camera()
        return context

    def perform_create(self, serializer):
        serializer.save(camera=self.get_camera())
