"""
One error shape for the whole API, so the frontend can always show `message`:

    {
      "message": "Readable text for the user.",
      "detail":  "Same text (kept for DRF-style clients).",
      "code":    "machine_readable_code",
      "errors":  {"email": ["Enter a valid email address."]}   # only on 400 field errors
    }

Set for every endpoint by REST_FRAMEWORK['EXCEPTION_HANDLER'] in config/settings.py.
Views raise the exceptions below (or DRF's own) and never build error bodies by hand.
"""

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.views import exception_handler
from rest_framework_simplejwt.exceptions import AuthenticationFailed as JWTAuthenticationFailed
from rest_framework_simplejwt.exceptions import InvalidToken

SESSION_EXPIRED = 'Your session has expired. Please sign in again.'


class InvalidCredentials(exceptions.APIException):
    """401 for a wrong email or password.

    Not a subclass of AuthenticationFailed on purpose: DRF turns that into a 403
    on views with no authentication classes, which the login view is.
    """

    status_code = status.HTTP_401_UNAUTHORIZED
    default_detail = 'Invalid email or password.'
    default_code = 'invalid_credentials'


class SessionExpired(exceptions.APIException):
    """401 for a refresh token that is expired, reused, logged out or otherwise invalid."""

    status_code = status.HTTP_401_UNAUTHORIZED
    default_detail = SESSION_EXPIRED
    default_code = 'session_expired'


class AccountInactive(exceptions.APIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = 'Your account is not active. Please contact your administrator.'
    default_code = 'account_inactive'


class OrganizationInactive(exceptions.APIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "Your organization's account is not active. Please contact your administrator."
    default_code = 'organization_inactive'


# Friendlier wording for DRF's built-in errors.
_MESSAGES = {
    'not_authenticated': 'Please sign in to continue.',
    'permission_denied': 'You do not have permission to do this.',
    'not_found': 'We could not find what you were looking for.',
    'parse_error': 'The request could not be read. Please send valid JSON.',
    'unsupported_media_type': 'Please send the request as JSON.',
}


def _field_label(field):
    return field.replace('_', ' ').capitalize()


def _first_message(errors):
    """The first readable message in a DRF validation error structure."""
    if isinstance(errors, dict):
        for field, value in errors.items():
            text = _first_message(value)
            if text is None:
                continue
            if not isinstance(field, str) or field in ('non_field_errors', 'detail'):
                return text  # list items are keyed by position: the outer field names them
            return f'{_field_label(field)}: {text}'
    elif isinstance(errors, (list, tuple)):
        for value in errors:
            text = _first_message(value)
            if text is not None:
                return text
    elif errors is not None:
        return str(errors)
    return None


def _body(message, code, errors=None, **extra):
    body = {'message': message, 'detail': message, 'code': code, **extra}
    if errors is not None:
        body['errors'] = errors
    return body


def api_exception_handler(exc, context):
    # Django's own 404 / 403 (e.g. from get_object_or_404) as their DRF versions,
    # so they get the friendly message and code below.
    if isinstance(exc, Http404):
        exc = exceptions.NotFound()
    elif isinstance(exc, DjangoPermissionDenied):
        exc = exceptions.PermissionDenied()
    elif isinstance(exc, DjangoValidationError):
        # A bad value reaching the database layer, e.g. ?branch=not-a-uuid in a list filter.
        exc = exceptions.ValidationError({'non_field_errors': exc.messages})
    response = exception_handler(exc, context)
    if response is None:
        # Not an API error (a bug): Django answers its normal 500.
        return None

    if isinstance(exc, exceptions.ValidationError):
        errors = exc.detail if isinstance(exc.detail, dict) else {'non_field_errors': exc.detail}
        message = _first_message(errors) or 'Please check the form and try again.'
        response.data = _body(message, 'invalid', errors=errors)
        return response

    if isinstance(exc, exceptions.Throttled):
        wait = int(exc.wait) if exc.wait is not None else None
        message = 'Too many attempts. Please try again'
        message += f' in {wait} seconds.' if wait else ' later.'
        response.data = _body(message, 'throttled', retry_after=wait)
        return response

    if isinstance(exc, (InvalidToken, JWTAuthenticationFailed)):
        # A bad, expired or revoked access token, or a user who was deactivated since.
        response.data = _body(SESSION_EXPIRED, 'token_not_valid')
        return response

    code = exc.get_codes() if isinstance(exc, exceptions.APIException) else 'error'
    code = code if isinstance(code, str) else 'error'
    detail = getattr(exc, 'detail', None)
    message = _MESSAGES.get(code) or (str(detail) if detail else 'Something went wrong.')
    response.data = _body(message, code)
    return response


class Conflict(exceptions.APIException):
    """409: the action clashes with other data (e.g. deleting something still in use)."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = 'This conflicts with other data. Please refresh and try again.'
    default_code = 'conflict'
