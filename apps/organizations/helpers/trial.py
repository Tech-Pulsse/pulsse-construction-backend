from datetime import timedelta
from zoneinfo import ZoneInfo

from core.enums import PilotStage

WEEK = timedelta(weeks=1)
FIRST_SHADOW_WEEK = 5


def _site_clock(branch, moment):
    return moment.astimezone(ZoneInfo(branch.time_zone or branch.organization.time_zone)).replace(tzinfo=None)


def week_now(branch, start, end, now):
    if start is None or now < start or (end is not None and now >= end):
        return None
    return (_site_clock(branch, now) - _site_clock(branch, start)) // WEEK + 1


def total_weeks(branch, start, end):
    if start is None or end is None:
        return None
    return -((_site_clock(branch, start) - _site_clock(branch, end)) // WEEK)


def first_shadow_start(pilot_from, time_zone):
    return pilot_from.astimezone(ZoneInfo(time_zone)) + (FIRST_SHADOW_WEEK - 1) * WEEK


def pilot_stage(branch, now):
    if branch.pilot_from is None:
        return None
    if now < branch.pilot_from:
        return PilotStage.NOT_STARTED
    if branch.pilot_until and now >= branch.pilot_until:
        return PilotStage.FINISHED
    if branch.shadow_until is None or branch.shadow_until <= branch.pilot_from:
        return PilotStage.SETUP
    if branch.shadow_from and now < branch.shadow_from:
        return PilotStage.SETUP
    return PilotStage.SHADOW if now < branch.shadow_until else PilotStage.LIVE
