"""Base for views under /api/organizations/<organization_id>/..."""

from django.shortcuts import get_object_or_404

from apps.organizations.models import Organization

from .authorization import check_organization_access


class OrganizationScopedMixin:
    """Ties a generic view to the organization in the URL.

    - Another organization's id answers 404 (superusers may use any).
    - Lists and lookups only see that organization's rows.
    - New rows are saved to that organization; the body cannot choose it.
    - Serializers get the organization as context['organization'].

    `organization_lookup` is the path from the model to its Organization, e.g.
    'branch__organization' for a model that belongs to a branch. Only a model with
    its own `organization` field gets it set on create; others set their parent.
    """

    lookup_field = 'uuid'
    organization_lookup = 'organization'

    def get_organization(self):
        if not hasattr(self, '_organization'):
            organization_id = self.kwargs['organization_id']
            check_organization_access(self.request.user, organization_id)
            self._organization = get_object_or_404(Organization, pk=organization_id)
        return self._organization

    def get_queryset(self):
        return super().get_queryset().filter(**{self.organization_lookup: self.get_organization()})

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if 'organization_id' in self.kwargs:  # absent when the API docs inspect the view
            context['organization'] = self.get_organization()
        return context

    def perform_create(self, serializer):
        if self.organization_lookup == 'organization':
            serializer.save(organization=self.get_organization())
        else:
            serializer.save()
