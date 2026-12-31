from django.utils import timezone
from rest_framework import serializers

from apps.accounts.models import User
from apps.organizations.helpers.time_zones import local_now, utc_offset
from apps.organizations.helpers.trial import FIRST_SHADOW_WEEK, first_shadow_start, pilot_stage, total_weeks, week_now
from apps.organizations.models import Branch, Brand
from core.enums import PilotStage

from . import schedule
from .common import validate_unique_name

TRIAL_DATES = ('pilot_from', 'pilot_until', 'shadow_from', 'shadow_until')


class BranchSerializer(serializers.ModelSerializer):
    """A branch (site). `uuid` is its id in URLs and on the AI box.

    - `brand`: the brand's uuid, or null. Must be in the same organization.
    - `manager`: a user id, or null. Must be in the same organization.
    - `effective_time_zone`: the branch's own time zone, else the organization's.
    - `effective_opening_hours`: the branch's own hours, else the organization's, else the default.
    The JSON fields' shapes are described in serializers/schedule.py.
    """

    brand = serializers.SlugRelatedField(
        slug_field='uuid', queryset=Brand.objects.none(), allow_null=True, required=False,
    )
    brand_name = serializers.CharField(source='brand.name', read_only=True, default=None)
    manager = serializers.PrimaryKeyRelatedField(queryset=User.objects.none(), allow_null=True, required=False)
    manager_name = serializers.SerializerMethodField()
    effective_time_zone = serializers.SerializerMethodField()
    effective_opening_hours = serializers.SerializerMethodField()
    local_time = serializers.SerializerMethodField(help_text='The time at the site now')
    utc_offset = serializers.SerializerMethodField(help_text='e.g. +03:00')
    is_open_now = serializers.SerializerMethodField(help_text='True while the site is inside its work hours')
    shadow_mode = serializers.BooleanField(read_only=True, help_text='True from shadow_from until shadow_until')
    pilot_mode = serializers.BooleanField(read_only=True, help_text='True from pilot_from until pilot_until')
    pilot_week = serializers.SerializerMethodField(help_text='The pilot week now, from 1. Null while it is off')
    pilot_total_weeks = serializers.SerializerMethodField()
    pilot_stage = serializers.SerializerMethodField()
    shadow_week = serializers.SerializerMethodField(help_text='The shadow mode week now, from 1. Null while it is off')
    shadow_total_weeks = serializers.SerializerMethodField()

    class Meta:
        model = Branch
        fields = [
            'uuid', 'name', 'code', 'branch_type', 'brand', 'brand_name', 'manager', 'manager_name', 'is_active',
            'address', 'city', 'state', 'zip_code', 'latitude', 'longitude',
            'time_zone', 'effective_time_zone', 'opening_hours', 'effective_opening_hours',
            'local_time', 'utc_offset', 'is_open_now', 'holiday_schedule', 'shifts',
            'services_available', 'capacity', 'number_of_employees', 'key_roles', 'special_hours',
            'pilot_from', 'pilot_until', 'pilot_mode', 'pilot_week', 'pilot_total_weeks', 'pilot_stage',
            'shadow_from', 'shadow_until', 'shadow_mode', 'shadow_week', 'shadow_total_weeks', 'config_version',
            'created_at', 'updated_at',
        ]
        read_only_fields = [
            'uuid', 'brand_name', 'manager_name', 'effective_time_zone', 'effective_opening_hours',
            'local_time', 'utc_offset', 'is_open_now',
            'pilot_mode', 'shadow_mode', 'config_version', 'created_at', 'updated_at',
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        organization = self.context.get('organization')
        if organization is not None:
            # Another organization's brand or user reads as "does not exist".
            self.fields['brand'].queryset = Brand.objects.filter(organization=organization)
            self.fields['manager'].queryset = User.objects.filter(organization=organization, is_active=True)

    def get_manager_name(self, branch) -> str | None:
        if branch.manager_id is None:
            return None
        return branch.manager.get_full_name() or branch.manager.email

    def get_effective_time_zone(self, branch) -> str:
        return branch.time_zone or branch.organization.time_zone

    def get_effective_opening_hours(self, branch) -> dict:
        return schedule.resolve_opening_hours(branch)[1]

    def _local_now(self, branch):
        return local_now(self.get_effective_time_zone(branch))

    def get_local_time(self, branch) -> str:
        return self._local_now(branch).isoformat(timespec='seconds')

    def get_utc_offset(self, branch) -> str:
        return utc_offset(self._local_now(branch))

    def get_is_open_now(self, branch) -> bool:
        return schedule.is_open_at(branch, self._local_now(branch))

    def get_pilot_week(self, branch) -> int | None:
        return week_now(branch, branch.pilot_from, branch.pilot_until, timezone.now())

    def get_pilot_total_weeks(self, branch) -> int | None:
        return total_weeks(branch, branch.pilot_from, branch.pilot_until)

    def get_pilot_stage(self, branch) -> PilotStage | None:
        stage = pilot_stage(branch, timezone.now())
        return stage.value if stage else None

    def get_shadow_week(self, branch) -> int | None:
        if branch.shadow_until is None:
            return None
        return week_now(branch, branch.shadow_from, branch.shadow_until, timezone.now())

    def get_shadow_total_weeks(self, branch) -> int | None:
        return total_weeks(branch, branch.shadow_from, branch.shadow_until)

    def validate_name(self, name):
        return validate_unique_name(self, Branch, name)

    def validate_opening_hours(self, value):
        return schedule.validate_opening_hours(value)

    def validate_holiday_schedule(self, value):
        return schedule.validate_holiday_schedule(value)

    def validate_shifts(self, value):
        return schedule.validate_shifts(value)

    def validate_key_roles(self, value):
        return schedule.validate_key_roles(value)

    def validate_services_available(self, value):
        return schedule.validate_services(value)

    def validate_special_hours(self, value):
        return schedule.validate_special_hours(value)

    def _check_trial_date(self, field, value, label):
        request = self.context.get('request')
        if value != getattr(self.instance, field, None) and not (
            request and request.user.has_permission_code('alert::Shadow')
        ):
            raise serializers.ValidationError(f'Only a super admin can change {label}.')
        return value

    def validate_shadow_from(self, value):
        return self._check_trial_date('shadow_from', value, 'shadow mode')

    def validate_shadow_until(self, value):
        return self._check_trial_date('shadow_until', value, 'shadow mode')

    def validate_pilot_from(self, value):
        return self._check_trial_date('pilot_from', value, 'the pilot dates')

    def validate_pilot_until(self, value):
        return self._check_trial_date('pilot_until', value, 'the pilot dates')

    def validate(self, data):
        saved = {field: getattr(self.instance, field, None) for field in TRIAL_DATES}
        if all(data.get(field, value) == value for field, value in saved.items()):
            return data
        if data.get('pilot_from', self) is None:
            data.setdefault('pilot_until', None)
        if data.get('shadow_until', self) is None:
            if self._shadow_ran_in_pilot(data, saved):
                data['shadow_from'] = saved['shadow_from']
                data['shadow_until'] = min(saved['shadow_until'], timezone.now())
            else:
                data.setdefault('shadow_from', None)
        if self._shadow_starts_now(data, saved):
            data['shadow_from'] = timezone.now().replace(microsecond=0)
        dates = {field: data.get(field, value) for field, value in saved.items()}
        errors = self._trial_date_errors(**dates)
        if not errors and not self._is_old_shadow(dates, saved):
            errors = self._shadow_in_pilot_errors(**dates, time_zone=self._time_zone(data))
        if errors:
            raise serializers.ValidationError(errors)
        return data

    @staticmethod
    def _shadow_ran_in_pilot(data, saved):
        pilot_from = data.get('pilot_from', saved['pilot_from'])
        shadow_from = saved['shadow_from']
        return bool(pilot_from and shadow_from and pilot_from <= shadow_from < timezone.now()
                    and data.get('shadow_from') is None)

    @staticmethod
    def _shadow_starts_now(data, saved):
        now = timezone.now()
        until = data.get('shadow_until', saved['shadow_until'])
        if until is None or until <= now or data.get('shadow_from'):
            return False
        ended = saved['shadow_until'] is not None and saved['shadow_until'] <= now
        return 'shadow_from' in data or saved['shadow_from'] is None or ended

    @staticmethod
    def _trial_date_errors(pilot_from, pilot_until, shadow_from, shadow_until):
        errors = {}
        if pilot_until and not pilot_from:
            errors['pilot_from'] = ['Set the date the pilot starts.']
        elif pilot_until and pilot_until <= pilot_from:
            errors['pilot_until'] = ['The pilot must end after it starts.']
        if shadow_from and not shadow_until:
            errors['shadow_until'] = ['Set the date shadow mode ends.']
        elif shadow_from and shadow_until <= shadow_from:
            errors['shadow_until'] = ['Shadow mode must end after it starts.']
        return errors

    @staticmethod
    def _is_old_shadow(dates, saved):
        until = dates['shadow_until']
        unchanged = all(dates[field] == saved[field] for field in ('shadow_from', 'shadow_until'))
        return unchanged and until is not None and until <= timezone.now()

    def _time_zone(self, data):
        own = data.get('time_zone', getattr(self.instance, 'time_zone', ''))
        return own or (self.instance.organization if self.instance else self.context['organization']).time_zone

    @staticmethod
    def _shadow_in_pilot_errors(pilot_from, pilot_until, shadow_from, shadow_until, time_zone):
        if not pilot_from or not shadow_from:
            return {}
        earliest = first_shadow_start(pilot_from, time_zone)
        if shadow_from < earliest:
            return {'shadow_from': [
                f'With a pilot, shadow mode can start only from week {FIRST_SHADOW_WEEK} '
                f'({earliest.day} {earliest:%b %Y}).',
            ]}
        if pilot_until and shadow_until > pilot_until:
            return {'shadow_until': ['Shadow mode cannot end after the pilot.']}
        return {}
