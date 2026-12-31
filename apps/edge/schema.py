"""Tells the API docs (drf-spectacular) how AI box tokens work."""

from drf_spectacular.extensions import OpenApiAuthenticationExtension


class EdgeBoxScheme(OpenApiAuthenticationExtension):
    target_class = 'apps.edge.authentication.EdgeBoxAuthentication'
    name = 'aiBoxToken'

    def get_security_definition(self, auto_schema):
        return {
            'type': 'http',
            'scheme': 'bearer',
            'description': "The AI box's own token: `Authorization: Bearer box_...`",
        }
