"""
Organization (tenant) checks: a user only ever sees their own organization's data.

Use both in every view that touches organization-owned rows:

    def get_queryset(self):
        return filter_by_organization(Site.objects.all(), self.request.user)

    def get_organization(self):
        check_organization_access(self.request.user, self.kwargs['organization_id'])
        ...

Only superusers see every organization. A user with no organization sees none, so
an account created without one cannot read other customers' data by mistake.

A refusal is a 404, not a 403, so a user cannot learn that another
organization's row exists.
"""

from rest_framework.exceptions import NotFound


def can_access_organization(user, organization_id) -> bool:
    if not (user and user.is_authenticated):
        return False
    if user.is_superuser:
        return True
    return user.organization_id is not None and str(user.organization_id) == str(organization_id)


def check_organization_access(user, organization_id) -> None:
    """Raise NotFound unless `user` may use organization `organization_id`."""
    if not can_access_organization(user, organization_id):
        raise NotFound


def filter_by_organization(queryset, user, field='organization'):
    """`queryset` cut down to the rows of the user's organization.

    `field` is the lookup from the model to its Organization, e.g. 'site__organization'.
    """
    if not (user and user.is_authenticated):
        return queryset.none()
    if user.is_superuser:
        return queryset
    if user.organization_id is None:
        return queryset.none()
    return queryset.filter(**{field: user.organization_id})
