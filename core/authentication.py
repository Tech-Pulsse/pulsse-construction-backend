from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed


class ActiveJWTAuthentication(JWTAuthentication):
    """SimpleJWT's access-token check, which already refuses inactive users and
    tokens issued before a password change, plus: the user's organization must be
    active. The default for every endpoint (REST_FRAMEWORK in config/settings.py),
    so deactivating an organization signs its users out of the whole API."""

    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        organization = user.organization
        if organization is not None and not organization.is_active:
            raise AuthenticationFailed('Organization is inactive.', code='organization_inactive')
        return user
