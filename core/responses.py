from rest_framework import serializers, status
from rest_framework.response import Response


def message_response(text, http_status=status.HTTP_200_OK):
    """A body with only a message, in the same shape errors use: {message, detail}."""
    return Response({'message': text, 'detail': text}, status=http_status)


class MessageSerializer(serializers.Serializer):
    """Shape of `message_response`, for the API docs."""

    message = serializers.CharField()
    detail = serializers.CharField()
