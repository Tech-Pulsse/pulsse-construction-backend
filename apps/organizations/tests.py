from django.test import TestCase
from rest_framework.exceptions import NotFound

from apps.accounts.models import User

from .helpers.authorization import check_organization_access, filter_by_organization
from .models import Organization


class OrganizationAccessTests(TestCase):
    def setUp(self):
        self.acme = Organization.objects.create(name='Acme')
        self.other = Organization.objects.create(name='Other')
        self.member = User.objects.create_user(email='a@acme.com', password='x', organization=self.acme)
        self.no_org = User.objects.create_user(email='n@none.com', password='x')
        self.superuser = User.objects.create_superuser(email='root@site.com', password='x')

    def test_member_sees_only_their_organization(self):
        check_organization_access(self.member, self.acme.id)
        check_organization_access(self.member, str(self.acme.id))  # URL kwargs may be strings
        with self.assertRaises(NotFound):
            check_organization_access(self.member, self.other.id)

    def test_user_without_organization_sees_none(self):
        with self.assertRaises(NotFound):
            check_organization_access(self.no_org, self.acme.id)
        self.assertFalse(filter_by_organization(Organization.objects.all(), self.no_org, field='id').exists())

    def test_superuser_sees_all(self):
        check_organization_access(self.superuser, self.other.id)
        self.assertEqual(filter_by_organization(Organization.objects.all(), self.superuser, field='id').count(), 2)

    def test_filter_keeps_only_own_rows(self):
        users = filter_by_organization(User.objects.all(), self.member)
        self.assertEqual(list(users), [self.member])
