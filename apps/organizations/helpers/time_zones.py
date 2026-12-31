import zoneinfo
from functools import lru_cache

from django.utils import timezone
from timezonefinder import TimezoneFinder

REGIONS = (
    'Africa/', 'America/', 'Antarctica/', 'Arctic/', 'Asia/', 'Atlantic/', 'Australia/', 'Europe/', 'Indian/',
    'Pacific/',
)


@lru_cache(maxsize=1)
def _finder():
    return TimezoneFinder()


def detect_time_zone(latitude, longitude):
    name = _finder().timezone_at_land(lat=float(latitude), lng=float(longitude))
    return name if name in zoneinfo.available_timezones() else None


def time_zone_names():
    return ['UTC', *sorted(name for name in zoneinfo.available_timezones() if name.startswith(REGIONS))]


def local_now(name):
    return timezone.now().astimezone(zoneinfo.ZoneInfo(name))


def utc_offset(moment):
    text = moment.strftime('%z')
    return f'{text[:3]}:{text[3:5]}'


def describe(name):
    moment = local_now(name)
    return {
        'time_zone': name,
        'utc_offset': utc_offset(moment),
        'local_time': moment.isoformat(timespec='seconds'),
    }
