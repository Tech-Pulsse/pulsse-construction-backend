import uuid
from uuid import uuid4

from django.conf import settings
from django.db import models
from django.db.models.functions import Lower

from core.enums import CameraState, LineSide, StreamStatus, ZoneType
from core.models import TimeStampedModel


class Camera(TimeStampedModel):
    """A camera on a branch (site), optionally inside one of its sections."""

    uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    branch = models.ForeignKey(
        'organizations.Branch',
        on_delete=models.PROTECT,  # a branch with cameras cannot be deleted
        related_name='cameras',
    )
    section = models.ForeignKey(
        'organizations.Section',
        on_delete=models.SET_NULL,  # deleting a section leaves its cameras on the branch
        related_name='cameras',
        null=True,
        blank=True,
    )
    name = models.CharField(max_length=255)
    stream_url = models.CharField(
        max_length=1000,
        blank=True,
        help_text='RTSP address for the AI box. May hold a password, so the API never returns it.',
    )
    is_main_entrance = models.BooleanField(default=False, help_text='Gate camera, used for people in / out counts.')
    is_active = models.BooleanField(default=True)
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, related_name='+', null=True, blank=True,
    )
    meta = models.JSONField(default=dict, blank=True, help_text='Free extra details: model, IP, resolution...')

    # Video stream
    stream_id = models.UUIDField(
        default=uuid4, unique=True, editable=False,
        help_text='Id of the stream on the streaming server. Not the camera uuid, so it can be shared with players.',
    )
    stream_status = models.CharField(max_length=20, choices=StreamStatus.choices, default=StreamStatus.INACTIVE)
    stream_status_at = models.DateTimeField(null=True, blank=True, help_text='When the AI box last reported it')
    stream_token_version = models.PositiveIntegerField(
        default=1, help_text='Raised by "rotate stream token": older viewing tokens stop working.',
    )
    stream_token_rotated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(Lower('name'), 'branch', name='unique_camera_name_per_branch'),
        ]

    def __str__(self):
        return f'{self.branch} / {self.name}'

    @property
    def state(self):
        """active / inactive / off: see CameraState."""
        if not self.is_active:
            return CameraState.OFF
        return CameraState.ACTIVE if self.stream_status == StreamStatus.ACTIVE else CameraState.INACTIVE


class Zone(TimeStampedModel):
    """A shape drawn on a camera's picture.

    `points` are [x, y] pairs from 0 to 1 (share of the picture's width and height),
    so a zone fits any resolution. A count line has 2 points and an `in_side`;
    every other type is a polygon of 3 or more points.
    """

    uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    camera = models.ForeignKey(Camera, on_delete=models.CASCADE, related_name='zones')
    name = models.CharField(max_length=255)
    zone_type = models.CharField(max_length=20, choices=ZoneType.choices)
    points = models.JSONField(help_text='[[x, y], ...] with 0 <= x, y <= 1')
    in_side = models.CharField(max_length=5, choices=LineSide.choices, blank=True, help_text='Count lines only')
    services = models.JSONField(default=list, blank=True, help_text='AI checks run in this zone: ZoneService values')
    is_outdoor = models.BooleanField(default=False, help_text='Needed for the midday heat check')
    is_active = models.BooleanField(default=True)

    # Crane zones only: the supervisor's lift switch, a backup to the AI.
    crane_name = models.CharField(max_length=255, blank=True)
    lift_on = models.BooleanField(default=False, help_text='On: anyone in this zone raises a crane alert.')
    lift_changed_at = models.DateTimeField(null=True, blank=True)
    lift_changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, related_name='+', null=True, blank=True,
    )

    class Meta:
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(Lower('name'), 'camera', name='unique_zone_name_per_camera'),
        ]

    def __str__(self):
        return f'{self.camera} / {self.name}'
