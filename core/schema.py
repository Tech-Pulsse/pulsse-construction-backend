"""Tells the API docs (drf-spectacular) how our auth classes work."""

from drf_spectacular.contrib.rest_framework_simplejwt import SimpleJWTScheme


class ActiveJWTScheme(SimpleJWTScheme):
    target_class = 'core.authentication.ActiveJWTAuthentication'
    name = 'jwtAuth'
