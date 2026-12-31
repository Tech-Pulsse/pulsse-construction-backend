"""
What the AI box reports. A repeat of an alert within 5 minutes is not saved (helpers/repeats.py):

    Alert        one row per safety alert (no PPE, fire, ...), with its photo
    PeopleCount  one row per gate per minute: people who crossed in and out
    AlertRead    one row per user per alert they have seen (no row = new for them)
    SkippedAlert the event_id of a repeat that was not saved

Alert and PeopleCount are keyed on the box's own `event_id`, so a batch the box sends twice is saved once.
Names of the camera, zone and gate are copied onto the row, so an alert still reads well
after its camera or zone is deleted.
"""


from django.conf import settings
from django.db import models

from core.enums import AlertDecision, AlertSeverity, AlertStatus, AlertType


def alert_photo_path(alert, filename):
    branch = alert.branch
    when = alert.occurred_at
    return f'alerts/{branch.organization_id}/{branch.uuid}/{when:%Y}/{when:%m}/{alert.uuid}.jpg'


class Alert(models.Model):
    uuid = models.UUIDField(unique=True, editable=False, help_text="The box's event_id")
    organization = models.ForeignKey('organizations.Organization', on_delete=models.PROTECT, related_name='alerts')
    number = models.PositiveIntegerField(help_text='Short id per organization, shown as ALR-1043')
    branch = models.ForeignKey('organizations.Branch', on_delete=models.PROTECT, related_name='alerts')
    camera = models.ForeignKey(
        'cameras.Camera', on_delete=models.SET_NULL, null=True, blank=True, related_name='alerts',
    )
    zone = models.ForeignKey('cameras.Zone', on_delete=models.SET_NULL, null=True, blank=True, related_name='alerts')
    edge_box = models.ForeignKey(
        'edge.EdgeBox', on_delete=models.SET_NULL, null=True, blank=True, related_name='alerts',
    )
    camera_name = models.CharField(max_length=255, blank=True)
    zone_name = models.CharField(max_length=255, blank=True)

    alert_type = models.CharField(max_length=20, choices=AlertType.choices)
    severity = models.CharField(max_length=10, choices=AlertSeverity.choices)
    status = models.CharField(max_length=12, choices=AlertStatus.choices, default=AlertStatus.OPEN)
    shadow = models.BooleanField(default=False, help_text='Saved during shadow mode: not shown live, no notice')
    setup = models.BooleanField(
        default=False, db_default=False,
        help_text='Came during the pilot, before shadow mode: only for super admins',
    )
    detail = models.CharField(max_length=255, blank=True, help_text='Short text, e.g. "No hard hat"')
    confidence = models.FloatField(null=True, blank=True)
    track_id = models.IntegerField(null=True, blank=True)
    data = models.JSONField(default=dict, blank=True, help_text="The box's data, as it came")

    occurred_at = models.DateTimeField(help_text='When it happened (the box time)')
    received_at = models.DateTimeField(auto_now_add=True)

    photo = models.FileField(upload_to=alert_photo_path, max_length=255, blank=True)
    photo_name = models.CharField(max_length=255, blank=True, help_text="The box's file name")

    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+',
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    note = models.TextField(blank=True)

    decision = models.CharField(
        max_length=10, choices=AlertDecision.choices, blank=True, default='', db_default='',
        help_text='Final decision on a reviewed alert. Blank: still waiting',
    )
    decision_note = models.TextField(blank=True, default='', db_default='')
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+',
    )
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-occurred_at']
        constraints = [
            models.UniqueConstraint('organization', 'number', name='unique_alert_number_per_organization'),
        ]
        indexes = [
            models.Index(fields=['branch', 'occurred_at']),
            models.Index(fields=['branch', 'status']),
            models.Index(fields=['camera', 'occurred_at']),
            models.Index(fields=['organization', 'received_at']),
            models.Index(fields=['organization', '-occurred_at', '-id']),
        ]

    def __str__(self):
        return f'ALR-{self.number} {self.alert_type}'


class SkippedAlert(models.Model):
    """A repeat of `alert` that was not saved. Kept so the box can send it, or its photo, again safely."""

    event_id = models.UUIDField(unique=True, editable=False)
    branch = models.ForeignKey('organizations.Branch', on_delete=models.CASCADE, related_name='+')
    alert = models.ForeignKey(Alert, on_delete=models.CASCADE, related_name='skipped')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.event_id} repeats {self.alert_id}'


class PeopleCount(models.Model):
    """Crossings of one count line (gate) in one period, usually a minute."""

    event_id = models.UUIDField(editable=False)
    branch = models.ForeignKey('organizations.Branch', on_delete=models.PROTECT, related_name='people_counts')
    camera = models.ForeignKey(
        'cameras.Camera', on_delete=models.SET_NULL, null=True, blank=True, related_name='people_counts',
    )
    gate = models.ForeignKey(
        'cameras.Zone', on_delete=models.SET_NULL, null=True, blank=True, related_name='people_counts',
        help_text='The count-line zone',
    )
    gate_uuid = models.UUIDField(help_text='Kept when the zone is deleted')
    gate_name = models.CharField(max_length=255, blank=True)
    edge_box = models.ForeignKey(
        'edge.EdgeBox', on_delete=models.SET_NULL, null=True, blank=True, related_name='people_counts',
    )
    period_start = models.DateTimeField()
    period_end = models.DateTimeField(help_text='Counts on the day of this time, in the branch time zone')
    in_count = models.PositiveIntegerField()
    out_count = models.PositiveIntegerField()
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-period_end']
        constraints = [
            models.UniqueConstraint('event_id', 'gate_uuid', name='unique_people_count_per_event_gate'),
        ]
        indexes = [models.Index(fields=['branch', 'period_end'])]

    def __str__(self):
        return f'{self.gate_name or self.gate_uuid} {self.period_end:%Y-%m-%d %H:%M} +{self.in_count}/-{self.out_count}'


class AlertRead(models.Model):
    """One user has seen one alert. No row = still new (unread) for that user.

    Each user has their own read state: one manager opening an alert does not hide it from the others.
    """

    alert = models.ForeignKey(Alert, on_delete=models.CASCADE, related_name='reads')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='alert_reads')
    read_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint('alert', 'user', name='unique_alert_read_per_user')]

    def __str__(self):
        return f'{self.user_id} read {self.alert_id}'
