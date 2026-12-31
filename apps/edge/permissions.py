from rest_framework.permissions import BasePermission

from .models import EdgeBox


class IsEdgeBox(BasePermission):
    """Only an AI box (authenticated by its token) passes."""

    message = 'Only an AI box can call this endpoint.'

    def has_permission(self, request, view):
        return isinstance(request.auth, EdgeBox)
