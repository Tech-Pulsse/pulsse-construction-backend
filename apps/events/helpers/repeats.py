from datetime import timedelta

from apps.events.models import Alert
from core.enums import AlertStatus

REPEAT_WINDOW = timedelta(minutes=5)


def repeat_key(alert):
    return (alert.branch_id, alert.camera_id, alert.zone_id, alert.alert_type, alert.detail, alert.track_id,
            alert.shadow, alert.setup)


class RecentAlerts:
    def __init__(self, alerts=()):
        self.by_key = {}
        for alert in alerts:
            self.add(alert)

    def add(self, alert):
        self.by_key.setdefault(repeat_key(alert), []).append(alert)

    def original_of(self, alert):
        for kept in reversed(self.by_key.get(repeat_key(alert), [])):
            if abs(alert.occurred_at - kept.occurred_at) < REPEAT_WINDOW:
                return kept
        return None


def split_repeats(branch, alerts):
    if not alerts:
        return [], []
    alerts = sorted(alerts, key=lambda alert: alert.occurred_at)
    recent = RecentAlerts(Alert.objects.filter(
        branch=branch,
        occurred_at__gt=alerts[0].occurred_at - REPEAT_WINDOW,
        occurred_at__lt=alerts[-1].occurred_at + REPEAT_WINDOW,
    ).order_by('occurred_at'))
    kept, repeats = [], []
    for alert in alerts:
        original = recent.original_of(alert)
        if original is None:
            recent.add(alert)
            kept.append(alert)
        else:
            repeats.append((alert, original))
    return kept, repeats


def saved_repeats():
    recent, repeats = RecentAlerts(), []
    for alert in Alert.objects.order_by('occurred_at', 'number'):
        handled = alert.status != AlertStatus.OPEN or alert.note
        if handled or recent.original_of(alert) is None:
            recent.add(alert)
        else:
            repeats.append(alert)
    return repeats
