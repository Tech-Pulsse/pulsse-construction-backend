from urllib.parse import urlsplit

from django.conf import settings
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.accounts.tokens import refresh_lifetime


def token_response(tokens: dict, **extra) -> Response:
    body = {key: value for key, value in tokens.items() if key != 'refresh'}
    response = Response({**body, **extra})
    response.set_cookie(
        settings.REFRESH_COOKIE_NAME,
        tokens['refresh'],
        max_age=refresh_lifetime(True) if tokens['remember'] else None,
        path=settings.REFRESH_COOKIE_PATH,
        secure=settings.REFRESH_COOKIE_SECURE,
        httponly=True,
        samesite=settings.REFRESH_COOKIE_SAMESITE,
    )
    return response


def read_refresh_cookie(request) -> str:
    origin = request.headers.get('Origin')
    if origin and not _origin_allowed(request, origin):
        raise PermissionDenied
    return request.COOKIES.get(settings.REFRESH_COOKIE_NAME, '')


def clear_refresh_cookie(response: Response) -> Response:
    response.delete_cookie(
        settings.REFRESH_COOKIE_NAME,
        path=settings.REFRESH_COOKIE_PATH,
        samesite=settings.REFRESH_COOKIE_SAMESITE,
    )
    return response


def _origin_allowed(request, origin: str) -> bool:
    return origin in settings.CORS_ALLOWED_ORIGINS or urlsplit(origin).netloc == request.get_host()
