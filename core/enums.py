"""Choice lists shared by more than one app."""

from django.db import models


class ZoneType(models.TextChoices):
    """What a zone drawn on a camera picture is for. Alerts name the zone they fired in."""

    DANGER = 'danger', 'Danger area'
    WORK = 'work', 'Work area'
    CRANE = 'crane', 'Crane zone'
    MUSTER = 'muster', 'Muster point'
    COUNT_LINE = 'count_line', 'Count line'  # a line, not an area: counts people in and out
    IGNORE = 'ignore', 'Ignore area'


class LineSide(models.TextChoices):
    """Side of a count line (walking from its first point to its second) that is "inside"."""

    LEFT = 'left', 'Left'
    RIGHT = 'right', 'Right'


class StreamStatus(models.TextChoices):
    """State of a camera's video stream, as last reported by the AI box."""

    ACTIVE = 'active', 'Active'
    INACTIVE = 'inactive', 'Inactive'  # not started yet, or turned off
    CONNECTING = 'connecting', 'Connecting'
    DISCONNECTED = 'disconnected', 'Disconnected'
    ERROR = 'error', 'Error'
    STOPPED = 'stopped', 'Stopped'
    PAUSED = 'paused', 'Paused'


class CameraState(models.TextChoices):
    """Simple camera state for lists and badges, worked out from is_active and stream_status."""

    ACTIVE = 'active', 'Active'  # turned on and the video is running
    INACTIVE = 'inactive', 'Inactive'  # turned on, but the video is not running
    OFF = 'off', 'Off'  # turned off (is_active = false)


class CraneStatus(models.TextChoices):
    """Lift switch and camera together, for the crane list."""

    LIFTING = 'lifting', 'Lifting'
    IDLE = 'idle', 'Not lifting'
    UNPROTECTED = 'unprotected', 'Lifting without a working camera'
    OFFLINE = 'offline', 'Camera not working'


class CraneProblem(models.TextChoices):
    """Why the AI cannot watch a crane zone."""

    ZONE_OFF = 'zone_off', 'The crane zone is turned off.'
    CAMERA_OFF = 'camera_off', 'The camera is turned off.'
    CAMERA_NOT_WORKING = 'camera_not_working', 'The camera is not sending video.'


class ZoneService(models.TextChoices):
    """AI checks the AI box runs inside a zone. A zone can have several.

    Which zone types each one allows is in apps/cameras/serializers/zone.py (SERVICE_ZONE_TYPES).
    """

    PPE = 'ppe', 'PPE check (helmet, vest)'
    INTRUSION = 'intrusion', 'No-entry alert'
    OCCUPANCY = 'occupancy', 'People in the area'
    DWELL_TIME = 'dwell_time', 'Time spent in the area'
    FALL = 'fall', 'Fall detection'
    FIRE_SMOKE = 'fire_smoke', 'Fire and smoke'
    VEHICLE_PROXIMITY = 'vehicle_proximity', 'Person near a machine or vehicle'
    PEOPLE_COUNT = 'people_count', 'People in / out count'
    AFTER_HOURS = 'after_hours', 'Person on site after work hours'
    MIDDAY_HEAT = 'midday_heat', 'Outdoor work in the midday heat'


class AlertType(models.TextChoices):
    """Safety alerts the AI box sends (POST /api/edge/events/). The rule number is the box's."""

    NO_PPE = 'no_ppe', 'No PPE'  # R1
    DANGER_ZONE = 'danger_zone', 'Danger zone'  # R2
    NEAR_MACHINE = 'near_machine', 'Near machine'  # R3
    CRANE_ZONE = 'crane_zone', 'Crane zone'  # R4
    AFTER_HOURS = 'after_hours', 'After hours'  # R6
    FIRE_SMOKE = 'fire_smoke', 'Fire or smoke'  # R7
    CAMERA_TAMPER = 'camera_tamper', 'Camera tamper'  # R8
    MIDDAY_HEAT = 'midday_heat', 'Midday heat'  # Extra (no box rule number)


class AlertSeverity(models.TextChoices):
    LOW = 'low', 'Low'
    MEDIUM = 'medium', 'Medium'
    HIGH = 'high', 'High'
    CRITICAL = 'critical', 'Critical'


class AlertStatus(models.TextChoices):
    OPEN = 'open', 'Open'
    RESOLVED = 'resolved', 'Fixed'
    FALSE_ALARM = 'false_alarm', 'False alarm'


class AlertDecision(models.TextChoices):
    """Final decision of the site manager or safety officer on a reviewed alert."""

    NO_ISSUE = 'no_issue', 'No issue'
    PROBLEM = 'problem', 'Still a problem'


class PilotStage(models.TextChoices):
    """Where a site is in its pilot, worked out from the pilot and shadow mode dates."""

    NOT_STARTED = 'not_started', 'Not started'
    SETUP = 'setup', 'Setup'
    SHADOW = 'shadow', 'Shadow mode'
    LIVE = 'live', 'Live alerts'
    FINISHED = 'finished', 'Finished'
