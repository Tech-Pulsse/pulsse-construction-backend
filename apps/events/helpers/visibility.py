def visible_to(alerts, user):
    if not user.has_permission_code('alert::ReadShadow'):
        alerts = alerts.filter(shadow=False)
    if not user.has_permission_code('alert::ReadSetup'):
        alerts = alerts.filter(setup=False)
    return alerts
