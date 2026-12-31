from django.db import transaction
from django.db.models import CharField, Value
from django.db.models.functions import Cast, Concat
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.generics import GenericAPIView
from rest_framework.response import Response

from apps.cameras.models import Zone
from apps.cameras.serializers import ZoneBulkSaveResultSerializer, ZoneBulkSaveSerializer, ZoneSerializer
from core.permissions import HasPermission

from .zone_base import CameraZoneMixin

MAX_ZONES = 50


@extend_schema(tags=['Zones'], request=ZoneBulkSaveSerializer, responses=ZoneBulkSaveResultSerializer)
class ZoneBulkSaveView(CameraZoneMixin, GenericAPIView):
    """POST {"zones": [...]}: save every zone of the camera at once (the "Save" of a drawing screen).

    A zone with `uuid` is updated, one without is created, and the camera's zones that are
    not in the list are deleted. All or nothing: one bad zone saves none.
    """

    permission_classes = [HasPermission.require('camera::Update')]
    serializer_class = ZoneBulkSaveSerializer

    def post(self, request, *args, **kwargs):
        items = request.data.get('zones') if isinstance(request.data, dict) else None
        if not isinstance(items, list):
            raise serializers.ValidationError({'zones': 'Send {"zones": [...]}: the list may be empty.'})
        if len(items) > MAX_ZONES:
            raise serializers.ValidationError({'zones': f'At most {MAX_ZONES} zones on one camera.'})

        camera = self.get_camera()
        existing = {str(zone.uuid): zone for zone in self.get_queryset()}
        checked = self._validate(items, existing)

        kept = {zone.pk for zone, _ in checked if zone is not None}
        with transaction.atomic():
            deleted, _ = Zone.objects.filter(camera=camera).exclude(pk__in=kept).delete()
            # Park kept zones on unique temporary names, so swapping two names does not clash.
            Zone.objects.filter(pk__in=kept).update(name=Concat(Value('~'), Cast('uuid', CharField())))
            for _, serializer in checked:
                serializer.save(camera=camera)

        zones = self.get_queryset().order_by('name')
        return Response({
            'created': sum(1 for zone, _ in checked if zone is None),
            'updated': len(kept),
            'deleted': deleted,
            'zones': ZoneSerializer(zones, many=True).data,
        })

    def _validate(self, items, existing):
        """[(zone or None, valid serializer)] for every item, or a 400 naming each bad item by position."""
        context = {**self.get_serializer_context(), 'skip_unique_name': True}
        checked, errors, names, seen = [], {}, {}, set()
        for index, item in enumerate(items):
            if not isinstance(item, dict):
                errors[index] = {'non_field_errors': ['Each zone must be an object.']}
                continue
            zone, item_errors = None, {}
            if item.get('uuid') is not None:
                zone = existing.get(str(item['uuid']).lower())
                if zone is None or zone.uuid in seen:
                    item_errors['uuid'] = ['Not a zone of this camera, or listed twice.']
                else:
                    seen.add(zone.uuid)
            data = {key: value for key, value in item.items() if key != 'uuid'}
            serializer = ZoneSerializer(zone, data=data, context=context)
            if not serializer.is_valid():
                item_errors.update(serializer.errors)
            else:
                name = serializer.validated_data['name'].lower()
                if name in names:
                    item_errors['name'] = [f'Same name as zone {names[name] + 1} in this list.']
                names.setdefault(name, index)
            if item_errors:
                errors[index] = item_errors
            checked.append((zone, serializer))
        if errors:
            raise serializers.ValidationError({'zones': errors})
        return checked
