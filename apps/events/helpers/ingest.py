"""
Save a batch of events from an AI box (POST /api/edge/events/).

Each event is checked on its own: a bad one is listed in `rejected` and the rest are still
saved. An event already saved (the box sends again after a network drop) is counted as a
duplicate and left alone. So is a repeat of the same alert within 5 minutes (repeats.py).
The site always comes from the box's token, never from the event.
"""

import logging
import uuid
from datetime import timedelta

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.cameras.models import Camera
from apps.events.helpers.repeats import split_repeats
from apps.events.models import Alert, PeopleCount, SkippedAlert
from apps.events.rules import SEVERITY, detail_text
from apps.organizations.helpers.trial import pilot_stage
from apps.organizations.models import Organization
from core.dates import parse_datetime
from core.enums import AlertType, PilotStage, ZoneType

logger = logging.getLogger(__name__)

MAX_BATCH = 200
PEOPLE_COUNT = 'people_count'
EVENT_TYPES = set(AlertType.values) | {PEOPLE_COUNT}
# Never stored, for privacy. Dropped (with a warning) if a box ever sends them.
PRIVATE_KEYS = {'face_id', 'face_visitor_id', 'visitor_face_id', 'gender', 'name', 'person_name', 'employee_id',
                'visitor_type'}


class Rejected(Exception):
    pass


def _uuid(value, label):
    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError, AttributeError):
        raise Rejected(f'{label} is not a valid uuid')


def _uuid_or_none(value):
    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError, AttributeError):
        return None


def _strip_private(event):
    found = PRIVATE_KEYS.intersection(event)
    data = event.get('data')
    if isinstance(data, dict):
        found |= PRIVATE_KEYS.intersection(data)
        event['data'] = {key: value for key, value in data.items() if key not in PRIVATE_KEYS}
    if found:
        logger.warning('AI box sent private fields %s in event %s: dropped', sorted(found), event.get('event_id'))
    return {key: value for key, value in event.items() if key not in PRIVATE_KEYS}


class SiteEvents:
    """Checks and saves events for one box's site."""

    def __init__(self, box):
        self.box = box
        self.branch = box.branch
        self.setup = pilot_stage(self.branch, timezone.now()) == PilotStage.SETUP
        cameras = Camera.objects.filter(branch=self.branch).prefetch_related('zones')
        self.cameras = {camera.uuid: camera for camera in cameras}
        self.zones = {zone.uuid: zone for camera in cameras for zone in camera.zones.all()}

    # ---------- checks ----------

    def check(self, event):
        """The clean event as a dict, or raise Rejected with the reason."""
        event_type = event.get('event_type')
        if event_type not in EVENT_TYPES:
            raise Rejected(f'unknown event_type: {event_type!r}')
        if str(event.get('site_id')) != str(self.branch.uuid):
            raise Rejected("site_id is not this box's site")
        camera = self.cameras.get(_uuid_or_none(event.get('camera_id')))
        if camera is None:  # also a box-made name like cam-dev-01
            raise Rejected('camera_id is not a camera of this site')
        when = parse_datetime(str(event.get('time') or ''))
        if when is None or when.tzinfo is None:
            raise Rejected('time must be an ISO 8601 UTC time, e.g. 2026-12-26T10:15:30.250Z')
        data = event.get('data')
        if not isinstance(data, dict):
            raise Rejected('data must be an object')
        clean = {'event_type': event_type, 'camera': camera, 'time': when, 'data': data}
        if event_type == PEOPLE_COUNT:
            clean['gates'], clean['period'] = self._check_count(camera, data)
        else:
            clean.update(self._check_alert(camera, event, data))
        return clean

    def _zone_of(self, camera, value, label):
        zone = self.zones.get(_uuid_or_none(value))
        if zone is None or zone.camera_id != camera.id:
            raise Rejected(f'{label} is not a zone of this camera')
        return zone

    def _check_alert(self, camera, event, data):
        confidence = event.get('confidence')
        if confidence is not None and (
            isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1
        ):
            raise Rejected('confidence must be a number from 0 to 1, or null')
        track_id = event.get('track_id')
        if track_id is not None and (isinstance(track_id, bool) or not isinstance(track_id, int)):
            raise Rejected('track_id must be a whole number, or null')
        photo = event.get('photo')
        if photo is not None and not (isinstance(photo, str) and len(photo) <= 255):
            raise Rejected('photo must be a file name of at most 255 characters, or null')
        zone_id = data.get('zone_id')
        return {
            'zone': None if zone_id is None else self._zone_of(camera, zone_id, 'data.zone_id'),
            'confidence': confidence,
            'track_id': track_id,
            'photo_name': photo or '',
            'shadow': event.get('shadow') is True,
        }

    def _check_count(self, camera, data):
        period = data.get('period_s')
        if isinstance(period, bool) or not isinstance(period, (int, float)) or not 0 < period <= 3600:
            raise Rejected('data.period_s must be a number of seconds from 1 to 3600')
        gates = data.get('gates')
        if not isinstance(gates, list):
            raise Rejected('data.gates must be a list')
        clean, seen = [], set()
        for gate in gates:
            if not isinstance(gate, dict):
                raise Rejected('each gate must be an object')
            zone = self._zone_of(camera, gate.get('gate_id'), 'gate_id')
            if zone.zone_type != ZoneType.COUNT_LINE:
                raise Rejected('gate_id must be a count-line zone')
            if zone.uuid in seen:
                raise Rejected('a gate is listed twice')
            seen.add(zone.uuid)
            counts = [gate.get('in'), gate.get('out')]
            if any(isinstance(n, bool) or not isinstance(n, int) or n < 0 for n in counts):
                raise Rejected('gate in and out must be whole numbers, 0 or more')
            clean.append((zone, *counts))
        return clean, timedelta(seconds=period)

    # ---------- saving ----------

    def _alert(self, event_id, event):
        camera, zone = event['camera'], event['zone']
        return Alert(
            uuid=event_id, organization_id=self.branch.organization_id, branch=self.branch, camera=camera,
            zone=zone, edge_box=self.box, camera_name=camera.name, zone_name=zone.name if zone else '',
            alert_type=event['event_type'], severity=SEVERITY[event['event_type']],
            setup=self.setup, shadow=not self.setup and (event['shadow'] or self.branch.shadow_mode),
            detail=detail_text(event['event_type'], event['data']),
            confidence=event['confidence'], track_id=event['track_id'], data=event['data'],
            occurred_at=event['time'], photo_name=event['photo_name'],
        )

    def _counts(self, event_id, event):
        return [
            PeopleCount(
                event_id=event_id, branch=self.branch, camera=event['camera'], gate=zone, gate_uuid=zone.uuid,
                gate_name=zone.name, edge_box=self.box, period_start=event['time'] - event['period'],
                period_end=event['time'], in_count=in_count, out_count=out_count,
            )
            for zone, in_count, out_count in event['gates']
        ]

    def save(self, events):
        """Save {event_id: clean event}. Returns (saved, already there)."""
        alerts = {event_id: e for event_id, e in events.items() if e['event_type'] != PEOPLE_COUNT}
        counts = {event_id: e for event_id, e in events.items() if e['event_type'] == PEOPLE_COUNT}
        with transaction.atomic():
            # One batch at a time per organization: alert numbers stay in order and unique.
            Organization.objects.select_for_update().filter(pk=self.branch.organization_id).first()
            old = set(Alert.objects.filter(uuid__in=alerts).values_list('uuid', flat=True))
            old |= set(SkippedAlert.objects.filter(event_id__in=alerts).values_list('event_id', flat=True))
            old |= set(PeopleCount.objects.filter(event_id__in=counts).values_list('event_id', flat=True))
            new_alerts, repeats = split_repeats(
                self.branch, [self._alert(event_id, e) for event_id, e in alerts.items() if event_id not in old],
            )
            if new_alerts:
                last = Alert.objects.filter(organization_id=self.branch.organization_id).aggregate(n=Max('number'))
                for number, alert in enumerate(new_alerts, start=(last['n'] or 1000) + 1):
                    alert.number = number
                Alert.objects.bulk_create(new_alerts)
            SkippedAlert.objects.bulk_create([
                SkippedAlert(event_id=alert.uuid, branch=self.branch, alert=original) for alert, original in repeats
            ])
            rows = [row for event_id, e in counts.items() if event_id not in old for row in self._counts(event_id, e)]
            PeopleCount.objects.bulk_create(rows, ignore_conflicts=True)
        duplicates = len(old) + len(repeats)
        return len(events) - duplicates, duplicates


def ingest(box, raw_events):
    """{"accepted", "duplicates", "rejected": [{"event_id", "error"}]} for a checked batch."""
    site = SiteEvents(box)
    events, rejected, repeats = {}, [], 0
    for raw in raw_events:
        if not isinstance(raw, dict):
            rejected.append({'event_id': None, 'error': 'each event must be an object'})
            continue
        raw = _strip_private(raw)
        try:
            event_id = _uuid(raw.get('event_id'), 'event_id')
            if event_id in events:
                repeats += 1  # the same event twice in one batch: keep the first
                continue
            events[event_id] = site.check(raw)
        except Rejected as error:
            rejected.append({'event_id': raw.get('event_id'), 'error': str(error)})
    saved, already = site.save(events) if events else (0, 0)
    return {'accepted': saved, 'duplicates': already + repeats, 'rejected': rejected}
