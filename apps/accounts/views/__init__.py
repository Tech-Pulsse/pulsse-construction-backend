"""
Authentication and role endpoints. One file per endpoint; every view is
re-exported here, so callers import from `apps.accounts.views`.

    POST /api/auth/login/             {email, password, remember} -> {access, user, ...} + refresh cookie
    POST /api/auth/logout/            cookie     -> 200, the refresh token is blacklisted, cookie deleted
    POST /api/auth/password/forgot/   {email}    -> always 200, never reveals which emails exist
    POST /api/auth/token/refresh/     cookie     -> new {access} + new cookie; the old refresh is spent
    GET  /api/auth/me/                Bearer access -> user

    GET  /api/roles/                  roles with their permission codes   (role::List)
    GET  /api/roles/permissions/      every permission code               (role::List)

Every error comes back as {message, detail, code} (see core/exceptions.py).
"""

from .auth_login import LoginView
from .auth_logout import LogoutView
from .auth_me import MeView
from .auth_password_forgot import ForgotPasswordView
from .auth_refresh import RefreshView
from .permission_list import PermissionListView
from .role_list import RoleListView

__all__ = [
    'ForgotPasswordView',
    'LoginView',
    'LogoutView',
    'MeView',
    'PermissionListView',
    'RefreshView',
    'RoleListView',
]
