def organization_active(user):
    """True when the user's organization may use the API (platform admins have none)."""
    return user.organization is None or user.organization.is_active
