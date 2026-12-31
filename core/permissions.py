"""
Permission checks for API views.

    from core.permissions import HasPermission

    class AlertResolveView(APIView):
        permission_classes = [HasPermission.require('alert::Resolve')]

    class BrandDetailView(RetrieveUpdateDestroyAPIView):    # one code per HTTP method
        permission_classes = [HasPermission.per_method(
            GET='brand::Read', PATCH='brand::Update', DELETE='brand::Delete',
        )]

A request passes when the user is signed in and holds the code through their role.
Superusers and holders of 'system::FullAccess' pass every check. A user with no
role passes none.
"""

from rest_framework.permissions import BasePermission

SIGNED_IN = 'signed-in'  # per_method value: any signed-in user (the view narrows what they see)


class HasPermission(BasePermission):
    required_permission = None
    method_permissions = None  # {'GET': code, ...}; HEAD and OPTIONS use GET's code
    message = 'You do not have permission to do this.'

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        code = self.required_permission or getattr(view, 'required_permission', None)
        if self.method_permissions is not None:
            if request.method not in getattr(view, 'allowed_methods', ()):
                return True  # the view does not do this method: let DRF answer 405
            method = 'GET' if request.method in ('HEAD', 'OPTIONS') else request.method
            code = self.method_permissions.get(method)
        if code == SIGNED_IN:
            return True
        if not code:
            # A check with no code would let everyone in; refuse instead, so a
            # forgotten code shows up as a 403 in testing, not as an open endpoint.
            return False
        return user.has_permission_code(code)

    @classmethod
    def require(cls, code):
        """A permission class that requires `code`."""
        return type(f'Require_{code}', (cls,), {'required_permission': code})

    @classmethod
    def per_method(cls, **codes):
        """A permission class that requires a different code per HTTP method.

        A method not listed is refused.
        """
        name = 'Require_' + '_'.join(f'{method}_{code}' for method, code in codes.items())
        return type(name, (cls,), {'method_permissions': codes})
