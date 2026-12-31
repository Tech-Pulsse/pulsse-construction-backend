"""
Shape checks for a branch's JSON fields. Each returns the clean value or raises
ValidationError with a message the user can act on.

    opening_hours     {"sunday": {"open": "07:00", "close": "18:00"}, "friday": "closed"}
                      A day not listed is a day off. close < open means the shift ends
                      the next morning (night work).
    holiday_schedule  {"2027-03-20": "Eid al-Fitr"}
    shifts            [{"name": "Night", "start": "18:00", "end": "06:00"}]
    key_roles         [{"name": "Safety officer", "person": "Omar Ali"}]
    services_available ["first aid", "canteen"]
    special_hours     [{"name": "Ramadan", "from": "2027-02-08", "to": "2027-03-09",
                        "open": "09:00", "close": "15:00"}]   replace opening_hours on those dates
"""

import re
from datetime import date, timedelta

from rest_framework.serializers import ValidationError

WEEKDAYS = ('monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday')
CLOSED = 'closed'
MAX_ITEMS = 100
_TIME = re.compile(r'^([01]\d|2[0-3]):[0-5]\d$')

# Used when neither the branch nor its organization has opening_hours:
# Saturday to Thursday 07:00-18:00, Friday off.
DEFAULT_OPENING_HOURS = {
    **{day: {'open': '07:00', 'close': '18:00'} for day in WEEKDAYS if day != 'friday'},
    'friday': CLOSED,
}


def resolve_opening_hours(branch):
    if branch.opening_hours is not None:
        return 'branch', branch.opening_hours
    if branch.organization.opening_hours is not None:
        return 'organization', branch.organization.opening_hours
    return 'default', DEFAULT_OPENING_HOURS


def _hours_on(branch, day):
    if day.isoformat() in branch.holiday_schedule:
        return None
    hours = resolve_opening_hours(branch)[1].get(WEEKDAYS[day.weekday()], CLOSED)
    if hours == CLOSED:
        return None
    for special in branch.special_hours:
        if special['from'] <= day.isoformat() <= special['to']:
            return special['open'], special['close']
    return hours['open'], hours['close']


def is_open_at(branch, moment):
    """`moment` is in the branch's own time zone. A night shift stays open until the next morning."""
    now = moment.strftime('%H:%M')
    today = _hours_on(branch, moment.date())
    if today:
        opens, closes = today
        if opens <= now and (now < closes or closes < opens):
            return True
    yesterday = _hours_on(branch, moment.date() - timedelta(days=1))
    return bool(yesterday) and yesterday[1] < yesterday[0] and now < yesterday[1]


def _time(value, label):
    if not isinstance(value, str) or not _TIME.match(value):
        raise ValidationError(f'{label} must be a time like "07:30" (24-hour).')
    return value


def _text(value, label, max_length=255):
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f'{label} is required.')
    if len(value) > max_length:
        raise ValidationError(f'{label} must be at most {max_length} characters.')
    return value.strip()


def _list_of_dicts(value, keys):
    if not isinstance(value, list):
        raise ValidationError('Must be a list.')
    if len(value) > MAX_ITEMS:
        raise ValidationError(f'At most {MAX_ITEMS} items.')
    for item in value:
        if not isinstance(item, dict) or set(item) != set(keys):
            raise ValidationError(f'Each item must have exactly: {", ".join(keys)}.')
    return value


def validate_opening_hours(value):
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ValidationError('Must be an object with weekdays as keys.')
    unknown = set(value) - set(WEEKDAYS)
    if unknown:
        raise ValidationError(f'Unknown day: {", ".join(sorted(unknown))}. Use: {", ".join(WEEKDAYS)}.')
    clean = {}
    for day in WEEKDAYS:
        if day not in value:
            continue
        hours = value[day]
        if hours == CLOSED:
            clean[day] = CLOSED
            continue
        if not isinstance(hours, dict) or set(hours) != {'open', 'close'}:
            raise ValidationError(f'{day.capitalize()}: use {{"open": "07:00", "close": "18:00"}} or "closed".')
        opens = _time(hours['open'], f'{day.capitalize()} open')
        closes = _time(hours['close'], f'{day.capitalize()} close')
        if opens == closes:
            raise ValidationError(f'{day.capitalize()}: open and close cannot be the same time.')
        clean[day] = {'open': opens, 'close': closes}
    return clean


def validate_holiday_schedule(value):
    if not isinstance(value, dict):
        raise ValidationError('Must be an object: {"YYYY-MM-DD": "name"}.')
    if len(value) > 366:
        raise ValidationError('At most 366 days.')
    for day, name in value.items():
        try:
            date.fromisoformat(day)
        except (TypeError, ValueError):
            raise ValidationError(f'"{day}" is not a date like "2027-03-20".')
        _text(name, f'Name for {day}', max_length=100)
    return dict(sorted(value.items()))


def validate_shifts(value):
    _list_of_dicts(value, ('name', 'start', 'end'))
    names = set()
    for shift in value:
        name = _text(shift['name'], 'Shift name', max_length=50)
        if name.lower() in names:
            raise ValidationError(f'Shift "{name}" is listed twice.')
        names.add(name.lower())
        if _time(shift['start'], f'{name} start') == _time(shift['end'], f'{name} end'):
            raise ValidationError(f'{name}: start and end cannot be the same time.')
    return value


def validate_key_roles(value):
    _list_of_dicts(value, ('name', 'person'))
    for role in value:
        _text(role['name'], 'Role name', max_length=100)
        _text(role['person'], 'Person', max_length=255)
    return value


def validate_services(value):
    if not isinstance(value, list):
        raise ValidationError('Must be a list of names.')
    if len(value) > MAX_ITEMS:
        raise ValidationError(f'At most {MAX_ITEMS} items.')
    return [_text(item, 'Service', max_length=100) for item in value]


def _date(value, label):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValidationError(f'{label} must be a date like "2027-03-20".')


def validate_special_hours(value):
    _list_of_dicts(value, ('name', 'from', 'to', 'open', 'close'))
    ranges = []
    for item in value:
        name = _text(item['name'], 'Name', max_length=100)
        starts, ends = _date(item['from'], f'{name} from'), _date(item['to'], f'{name} to')
        if ends < starts:
            raise ValidationError(f'{name}: "to" cannot be before "from".')
        if _time(item['open'], f'{name} open') == _time(item['close'], f'{name} close'):
            raise ValidationError(f'{name}: open and close cannot be the same time.')
        for other, other_starts, other_ends in ranges:
            if starts <= other_ends and other_starts <= ends:
                raise ValidationError(f'{name} overlaps {other}: one date can have only one set of hours.')
        ranges.append((name, starts, ends))
    return sorted(value, key=lambda item: item['from'])
