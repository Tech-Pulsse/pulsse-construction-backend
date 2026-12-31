import uuid
import zoneinfo

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone

from core.models import TimeStampedModel


def validate_time_zone(value):
    """An IANA time zone name such as 'Asia/Riyadh'."""
    if value and value not in zoneinfo.available_timezones():
        raise ValidationError(f"'{value}' is not a known time zone. Use a name like 'Asia/Riyadh'.")


def default_time_zone():
    return settings.DEFAULT_TIME_ZONE


class Organization(TimeStampedModel):
    """A customer company (the contractor). Users belong to one organization."""

    name = models.CharField(max_length=255)
    is_active = models.BooleanField(
        default=True,
        help_text='Inactive: none of its users can sign in or use the API.',
    )
    address = models.TextField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    country = models.CharField(max_length=100, blank=True)
    time_zone = models.CharField(
        max_length=64,
        default=default_time_zone,
        validators=[validate_time_zone],
        help_text="IANA name, e.g. 'Asia/Riyadh'. Used for work hours and reports. A branch can set its own.",
    )
    opening_hours = models.JSONField(
        null=True, blank=True,
        help_text='Work hours for branches without their own. Null: use the fixed default. Same shape as on a branch.',
    )

    class Meta:
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(Lower('name'), name='unique_organization_name'),
        ]

    def __str__(self):
        return self.name


class Brand(TimeStampedModel):
    """A brand (franchise) inside an organization. Groups branches; optional."""

    uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name='brands')
    name = models.CharField(max_length=255)
    code = models.CharField(max_length=50, blank=True, help_text='Short code, e.g. BRD-001')
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    # Franchise details (all optional)
    contact_name = models.CharField(max_length=255, blank=True, help_text='Franchisee: person or company')
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=30, blank=True)
    territory = models.CharField(max_length=255, blank=True, help_text="Area covered, e.g. 'Central Region'")
    contract_start_date = models.DateField(null=True, blank=True)
    contract_end_date = models.DateField(null=True, blank=True)
    royalty_percentage = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text='Fee charged to the franchisee, 0 to 100',
    )

    class Meta:
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(Lower('name'), 'organization', name='unique_brand_name_per_organization'),
        ]

    def __str__(self):
        return self.name


class Branch(TimeStampedModel):
    """A branch: one construction site. Cameras and zones will hang off it.

    The AI box on the site knows its branch by `uuid` (LOCATION_ID).
    """

    uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name='branches')
    brand = models.ForeignKey(
        Brand,
        on_delete=models.PROTECT,  # a brand with branches cannot be deleted
        related_name='branches',
        null=True,
        blank=True,
    )
    name = models.CharField(max_length=255)
    code = models.CharField(max_length=50, blank=True, help_text='Short site code, e.g. RUH-01')
    branch_type = models.CharField(max_length=50, blank=True, help_text="e.g. 'residential', 'road', 'industrial'")
    manager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='managed_branches',
        null=True,
        blank=True,
        help_text='Site manager. Must be a user of the same organization.',
    )
    is_active = models.BooleanField(default=True)

    # Location
    address = models.CharField(max_length=500, blank=True)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)
    zip_code = models.CharField(max_length=20, blank=True)
    latitude = models.DecimalField(
        max_digits=10, decimal_places=8, null=True, blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.DecimalField(
        max_digits=11, decimal_places=8, null=True, blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )

    # Operations. Shapes are checked in serializers/schedule.py.
    time_zone = models.CharField(
        max_length=64, blank=True, validators=[validate_time_zone],
        help_text="Blank: use the organization's time zone.",
    )
    opening_hours = models.JSONField(
        null=True, blank=True,
        help_text="Work hours per weekday. Null: use the organization's. "
                  '{"sunday": {"open": "07:00", "close": "18:00"}, "friday": "closed"}',
    )
    holiday_schedule = models.JSONField(
        default=dict, blank=True, help_text='Full days off: {"2027-03-20": "Eid al-Fitr"}',
    )
    shifts = models.JSONField(
        default=list, blank=True, help_text='[{"name": "Night", "start": "18:00", "end": "06:00"}]',
    )
    services_available = models.JSONField(
        default=list, blank=True, help_text='Facilities on site, e.g. ["first aid", "canteen"]',
    )
    capacity = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)], help_text='Site area in square meters',
    )
    number_of_employees = models.PositiveIntegerField(null=True, blank=True, help_text='Planned workers on site')
    key_roles = models.JSONField(
        default=list, blank=True, help_text='[{"name": "Safety officer", "person": "Omar Ali"}]',
    )
    special_hours = models.JSONField(
        default=list, blank=True,
        help_text='Date ranges with other hours: '
                  '[{"name": "Ramadan", "from": "2027-02-08", "to": "2027-03-09", "open": "09:00", "close": "15:00"}]',
    )

    # Pilot
    pilot_from = models.DateTimeField(
        null=True, blank=True, help_text='The pilot (first trial on the site) starts at this time.',
    )
    pilot_until = models.DateTimeField(null=True, blank=True, help_text='The pilot ends at this time.')

    # AI box
    shadow_from = models.DateTimeField(
        null=True, blank=True, help_text='Shadow mode starts at this time. Null: at once.',
    )
    shadow_until = models.DateTimeField(
        null=True, blank=True, help_text='Shadow mode (alerts saved, not shown live) is on until this time.',
    )
    config_version = models.PositiveIntegerField(
        default=1, editable=False, help_text="Raised on every change the site's AI boxes must pick up.",
    )
    config_updated_at = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        ordering = ['name']
        verbose_name_plural = 'branches'
        constraints = [
            models.UniqueConstraint(Lower('name'), 'organization', name='unique_branch_name_per_organization'),
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        # Never write the config version from a loaded copy: it may be stale, and writing it
        # back would undo a raise made meanwhile. Only apps/edge/helpers/config_version.py changes it.
        if not self._state.adding and kwargs.get('update_fields') is None:
            kwargs['update_fields'] = [
                field.name for field in self._meta.concrete_fields
                if not field.primary_key and field.name not in self.CONFIG_VERSION_FIELDS
            ]
        super().save(*args, **kwargs)

    CONFIG_VERSION_FIELDS = ('config_version', 'config_updated_at')

    @property
    def shadow_mode(self):
        now = timezone.now()
        return self.shadow_until is not None and (self.shadow_from or now) <= now < self.shadow_until

    @property
    def pilot_mode(self):
        now = timezone.now()
        return self.pilot_from is not None and self.pilot_from <= now and (
            self.pilot_until is None or now < self.pilot_until
        )


class Section(TimeStampedModel):
    """A part of a branch (site), e.g. 'Tower A' or 'Machinery yard'. Cameras can sit in one."""

    uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name='sections')
    name = models.CharField(max_length=255)
    code = models.CharField(max_length=50, blank=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(Lower('name'), 'branch', name='unique_section_name_per_branch'),
        ]

    def __str__(self):
        return f'{self.branch} / {self.name}'
