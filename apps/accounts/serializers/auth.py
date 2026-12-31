"""Request and response bodies of the auth endpoints."""

from rest_framework import serializers

from .user import UserSerializer


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(trim_whitespace=False, write_only=True)
    remember = serializers.BooleanField(required=False, default=False)


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()


# Response shapes, used for the API docs.

class AccessTokenSerializer(serializers.Serializer):
    access = serializers.CharField()
    access_expires_at = serializers.DateTimeField()
    refresh_expires_at = serializers.DateTimeField()
    remember = serializers.BooleanField()


class LoginResponseSerializer(AccessTokenSerializer):
    user = UserSerializer()
