from django.urls import reverse

from apps.accounts.models import User
from apps.organizations.models import Branch, Organization

from .test_brand_branch import PASSWORD, BrandBranchTestCase


class OrganizationTests(BrandBranchTestCase):
    def setUp(self):
        super().setUp()
        self.root = User.objects.create_superuser(email='root@site.com', password=PASSWORD)
        self.list_url = reverse('organization-list')

    def url(self, org):
        return reverse('organization-detail', args=[org.id])

    def test_platform_admin_lists_all_members_only_their_own(self):
        self.as_user(self.root)
        self.assertEqual(self.client.get(self.list_url).data['count'], 2)
        self.as_user(self.viewer)
        data = self.client.get(self.list_url).data
        self.assertEqual([o['name'] for o in data['results']], ['Acme'])
        self.assertEqual(data['results'][0]['user_count'], 3)

    def test_only_platform_admin_creates(self):
        self.assertEqual(self.client.post(self.list_url, {'name': 'New Co'}).status_code, 403)  # owner
        self.as_user(self.root)
        response = self.client.post(self.list_url, {'name': ' New Co ', 'country': 'Saudi Arabia'})
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['name'], 'New Co')
        self.assertEqual(response.data['time_zone'], 'Asia/Riyadh')
        self.assertEqual(response.data['user_count'], 0)
        self.assertIn('name', self.client.post(self.list_url, {'name': 'new co'}).data['errors'])
        response = self.client.post(self.list_url, {'name': 'X', 'time_zone': 'Nowhere'})
        self.assertIn('time_zone', response.data['errors'])

    def test_member_reads_and_owner_edits_their_own(self):
        self.as_user(self.viewer)
        self.assertEqual(self.client.get(self.url(self.org)).status_code, 200)
        self.assertEqual(self.client.get(self.url(self.other_org)).status_code, 404)
        self.assertEqual(self.client.patch(self.url(self.org), {'phone': '1'}).status_code, 403)
        self.as_user(self.owner)
        response = self.client.patch(self.url(self.org), {'phone': '+966 11 000 0000', 'time_zone': 'Asia/Dubai'})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(self.client.patch(self.url(self.other_org), {'phone': '1'}).status_code, 404)

    def add_branch(self, **fields):
        return self.client.post(self.branches_url(), fields, format='json')

    def test_opening_hours_are_the_default_for_branches(self):
        self.as_user(self.owner)
        hours = {'sunday': {'open': '08:00', 'close': '17:00'}, 'friday': 'closed'}
        own = {'sunday': {'open': '06:00', 'close': '14:00'}}
        self.assertEqual(self.add_branch(name='A').data['effective_opening_hours']['sunday']['open'], '07:00')
        response = self.client.patch(self.url(self.org), {'opening_hours': hours})
        self.assertEqual((response.status_code, response.data['opening_hours']), (200, hours))
        branch = self.add_branch(name='B').data
        self.assertEqual((branch['opening_hours'], branch['effective_opening_hours']), (None, hours))
        self.assertEqual(self.add_branch(name='C', opening_hours=own).data['effective_opening_hours'], own)
        response = self.client.patch(self.url(self.org), {'opening_hours': {'funday': 'closed'}})
        self.assertIn('opening_hours', response.data['errors'])
        response = self.client.patch(self.url(self.org), {'opening_hours': None})
        self.assertIsNone(response.data['opening_hours'])

    def test_only_platform_admin_activates_or_deactivates(self):
        response = self.client.patch(self.url(self.org), {'is_active': False})  # owner
        self.assertIn('is_active', response.data['errors'])
        self.assertEqual(self.client.patch(self.url(self.org), {'is_active': True}).status_code, 200)  # no change
        self.as_user(self.root)
        self.assertEqual(self.client.patch(self.url(self.org), {'is_active': False}).status_code, 200)
        self.org.refresh_from_db()
        self.assertFalse(self.org.is_active)

    def test_delete_only_when_empty_and_only_platform_admin(self):
        empty = Organization.objects.create(name='Empty')
        self.assertEqual(self.client.delete(self.url(self.org)).status_code, 403)  # owner
        self.as_user(self.root)
        self.assertEqual(self.client.delete(self.url(self.org)).status_code, 409)  # has users
        Branch.objects.create(organization=empty, name='S')
        self.assertEqual(self.client.delete(self.url(empty)).status_code, 409)  # has a branch
        empty.branches.all().delete()
        self.assertEqual(self.client.delete(self.url(empty)).status_code, 204)


class OrganizationFirstUserTests(BrandBranchTestCase):
    def setUp(self):
        super().setUp()
        self.as_user(User.objects.create_superuser(email='root@site.com', password=PASSWORD))
        self.list_url = reverse('organization-list')

    def post(self, **first_user):
        body = {'email': 'boss@newco.com', 'password': 'Strong-pass-123', **first_user}
        return self.client.post(self.list_url, {'name': 'New Co', 'first_user': body})

    def test_creates_organization_and_first_user_with_chosen_role(self):
        response = self.post(first_name='Sara', role='admin')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['user_count'], 1)
        first = response.data['first_user']
        self.assertEqual((first['email'], first['role'], first['role_label']),
                         ('boss@newco.com', 'admin', 'Admin'))
        self.assertNotIn('password', first)
        user = User.objects.get(email='boss@newco.com')
        self.assertEqual(user.organization.name, 'New Co')
        self.assertTrue(user.check_password('Strong-pass-123'))
        self.assertFalse(user.is_superuser)

    def test_role_defaults_to_owner_and_only_built_in_roles(self):
        self.assertEqual(self.post().data['first_user']['role'], 'owner')
        response = self.client.post(self.list_url, {'name': 'Co 2', 'first_user': {
            'email': 'x@co2.com', 'password': 'Strong-pass-123', 'role': 'king'}})
        self.assertIn('first_user', response.data['errors'])

    def test_bad_user_saves_nothing(self):
        for bad in [{'email': 'OWNER@acme.com'}, {'password': '123'}]:
            response = self.post(**bad)
            self.assertEqual(response.status_code, 400, response.data)
            self.assertIn('first_user', response.data['errors'])
        self.assertFalse(Organization.objects.filter(name='New Co').exists())

    def test_without_first_user_still_works(self):
        response = self.client.post(self.list_url, {'name': 'Solo'})
        self.assertEqual(response.status_code, 201, response.data)
        self.assertNotIn('first_user', response.data)
