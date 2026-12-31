"""
Fixed facts of each alert type: severity, the box's rule code (R1 … R8, "Extra") and the
short "detail" text. The backend sets them; the AI box sends none of them.
"""

from core.enums import AlertSeverity, AlertType

SEVERITY = {
    AlertType.NO_PPE: AlertSeverity.MEDIUM,
    AlertType.DANGER_ZONE: AlertSeverity.HIGH,
    AlertType.NEAR_MACHINE: AlertSeverity.CRITICAL,
    AlertType.CRANE_ZONE: AlertSeverity.CRITICAL,
    AlertType.AFTER_HOURS: AlertSeverity.MEDIUM,
    AlertType.FIRE_SMOKE: AlertSeverity.CRITICAL,
    AlertType.CAMERA_TAMPER: AlertSeverity.HIGH,
    AlertType.MIDDAY_HEAT: AlertSeverity.LOW,
}

_PPE = {'hard_hat': 'hard hat', 'vest': 'vest'}
_TAMPER = {'dark': 'View blocked', 'blurred': 'Blurred', 'moved': 'Camera moved'}


def _no_ppe(data):
    missing = [_PPE.get(item, str(item).replace('_', ' ')) for item in data.get('missing') or []]
    return f'No {" or ".join(missing)}' if missing else 'Missing PPE'


def _seconds(value):
    try:
        return f'{round(float(value))} s'
    except (TypeError, ValueError):
        return None


def detail_text(alert_type, data):
    """The short text shown on the Alerts page, e.g. "No hard hat or vest"."""
    data = data if isinstance(data, dict) else {}
    if alert_type == AlertType.NO_PPE:
        return _no_ppe(data)
    if alert_type == AlertType.DANGER_ZONE:
        seconds = _seconds(data.get('dwell_s'))
        return f'In zone for {seconds}' if seconds else 'In danger zone'
    if alert_type == AlertType.NEAR_MACHINE:
        return f'Near {data.get("machine") or "a machine"}'.replace('_', ' ')
    if alert_type == AlertType.CRANE_ZONE:
        return 'Under crane, lift on' if data.get('lift_on') else 'Under crane'
    if alert_type == AlertType.AFTER_HOURS:
        return 'Car on site' if data.get('object') == 'car' else 'Person on site'
    if alert_type == AlertType.FIRE_SMOKE:
        return 'Smoke' if data.get('kind') == 'smoke' else 'Fire'
    if alert_type == AlertType.CAMERA_TAMPER:
        return _TAMPER.get(data.get('reason'), 'Camera tampered')
    return 'Outdoor work at midday'


RULE = {
    AlertType.NO_PPE: 'R1',
    AlertType.DANGER_ZONE: 'R2',
    AlertType.NEAR_MACHINE: 'R3',
    AlertType.CRANE_ZONE: 'R4',
    AlertType.AFTER_HOURS: 'R6',
    AlertType.FIRE_SMOKE: 'R7',
    AlertType.CAMERA_TAMPER: 'R8',
    AlertType.MIDDAY_HEAT: 'Extra',
}
