from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import Permission, Role, User
from apps.organizations.models import Branch, Brand, Organization

PASSWORD = 'Strong-pass-123'


class BrandBranchTestCase(APITestCase):
    def setUp(self):
        call_command('seed_roles', stdout=StringIO())
        roles = {role.key: role for role in Role.objects.all()}
        self.org = Organization.objects.create(name='Acme')
        self.other_org = Organization.objects.create(name='Other')
        self.owner = User.objects.create_user(
            email='owner@acme.com', password=PASSWORD, organization=self.org, role=roles['owner'])
        self.admin = User.objects.create_user(
            email='admin@acme.com', password=PASSWORD, organization=self.org, role=roles['admin'])
        self.viewer = User.objects.create_user(
            email='viewer@acme.com', password=PASSWORD, organization=self.org, role=roles['viewer'])
        self.as_user(self.owner)

    def as_user(self, user):
        self.client.force_authenticate(user)

    def brands_url(self, org=None):
        return reverse('brand-list', args=[(org or self.org).id])

    def brand_url(self, brand):
        return reverse('brand-detail', args=[brand.organization_id, brand.uuid])

    def branches_url(self, org=None):
        return reverse('branch-list', args=[(org or self.org).id])

    def branch_url(self, branch):
        return reverse('branch-detail', args=[branch.organization_id, branch.uuid])


class BrandTests(BrandBranchTestCase):
    def test_create_list_read_update(self):
        response = self.client.post(self.brands_url(), {'name': ' Acme Homes ', 'description': 'Villas'})
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['name'], 'Acme Homes')
        brand = Brand.objects.get(uuid=response.data['uuid'])
        self.assertEqual(brand.organization, self.org)

        listed = self.client.get(self.brands_url()).data
        self.assertEqual(listed['count'], 1)
        self.assertEqual(listed['results'][0]['branch_count'], 0)

        response = self.client.patch(self.brand_url(brand), {'name': 'Acme Towers'})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(self.client.get(self.brand_url(brand)).data['name'], 'Acme Towers')

    def test_body_cannot_choose_the_organization(self):
        self.client.post(self.brands_url(), {'name': 'B', 'organization': self.other_org.id})
        self.assertEqual(Brand.objects.get(name='B').organization, self.org)

    def test_duplicate_name_is_400_in_any_case(self):
        Brand.objects.create(organization=self.org, name='Acme Homes')
        response = self.client.post(self.brands_url(), {'name': 'acme homes'})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['code'], 'invalid')
        self.assertIn('name', response.data['errors'])
        # The same name in another organization is fine.
        Brand.objects.create(organization=self.other_org, name='Shared')
        self.assertEqual(self.client.post(self.brands_url(), {'name': 'Shared'}).status_code, 201)

    def test_delete_only_without_branches(self):
        brand = Brand.objects.create(organization=self.org, name='B')
        branch = Branch.objects.create(organization=self.org, brand=brand, name='Site 1')
        response = self.client.delete(self.brand_url(brand))
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data['code'], 'conflict')
        branch.delete()
        self.assertEqual(self.client.delete(self.brand_url(brand)).status_code, 204)
        self.assertFalse(Brand.objects.filter(pk=brand.pk).exists())

    def test_put_is_not_allowed(self):
        brand = Brand.objects.create(organization=self.org, name='B')
        self.assertEqual(self.client.put(self.brand_url(brand), {'name': 'X'}).status_code, 405)


class BranchTests(BrandBranchTestCase):
    def test_create_with_brand_and_filter(self):
        brand = Brand.objects.create(organization=self.org, name='Acme Homes')
        response = self.client.post(self.branches_url(), {
            'name': 'Riyadh North', 'code': 'RUH-01', 'city': 'Riyadh', 'brand': str(brand.uuid),
        })
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['brand'], brand.uuid)
        self.assertEqual(response.data['brand_name'], 'Acme Homes')
        Branch.objects.create(organization=self.org, name='No brand site')

        everything = self.client.get(self.branches_url()).data
        self.assertEqual(everything['count'], 2)
        only_brand = self.client.get(self.branches_url(), {'brand': str(brand.uuid)}).data
        self.assertEqual([b['name'] for b in only_brand['results']], ['Riyadh North'])
        self.assertEqual(self.client.get(self.branches_url(), {'search': 'riyadh'}).data['count'], 1)

    def test_brand_of_another_organization_is_refused(self):
        foreign = Brand.objects.create(organization=self.other_org, name='Foreign')
        response = self.client.post(self.branches_url(), {'name': 'S', 'brand': str(foreign.uuid)})
        self.assertEqual(response.status_code, 400)
        self.assertIn('brand', response.data['errors'])

    def test_update_clear_brand_and_delete(self):
        brand = Brand.objects.create(organization=self.org, name='B')
        branch = Branch.objects.create(organization=self.org, brand=brand, name='Site')
        response = self.client.patch(self.branch_url(branch), {'brand': None, 'is_active': False}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        branch.refresh_from_db()
        self.assertIsNone(branch.brand)
        self.assertFalse(branch.is_active)
        self.assertEqual(self.client.delete(self.branch_url(branch)).status_code, 204)


class AccessTests(BrandBranchTestCase):
    def test_signed_out_is_401(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(self.branches_url()).status_code, 401)

    def test_not_found_has_the_friendly_message(self):
        for url in (reverse('branch-list', args=[999999]), self.branch_url(Branch(organization=self.org))):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 404)
                self.assertEqual(response.data['code'], 'not_found')
                self.assertEqual(response.data['message'], 'We could not find what you were looking for.')

    def test_another_organization_is_404(self):
        foreign_branch = Branch.objects.create(organization=self.other_org, name='Theirs')
        self.assertEqual(self.client.get(self.branches_url(self.other_org)).status_code, 404)
        self.assertEqual(self.client.post(self.brands_url(self.other_org), {'name': 'X'}).status_code, 404)
        self.assertEqual(self.client.get(self.branch_url(foreign_branch)).status_code, 404)
        # Their row under our organization's URL is not found either.
        url = reverse('branch-detail', args=[self.org.id, foreign_branch.uuid])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_superuser_can_use_any_organization(self):
        self.as_user(User.objects.create_superuser(email='root@site.com', password=PASSWORD))
        self.assertEqual(self.client.post(self.branches_url(self.other_org), {'name': 'S'}).status_code, 201)

    def test_viewer_reads_but_cannot_change(self):
        brand = Brand.objects.create(organization=self.org, name='B')
        branch = Branch.objects.create(organization=self.org, name='Site')
        self.as_user(self.viewer)
        self.assertEqual(self.client.get(self.brands_url()).status_code, 200)
        self.assertEqual(self.client.get(self.branch_url(branch)).status_code, 200)
        self.assertEqual(self.client.post(self.brands_url(), {'name': 'X'}).status_code, 403)
        self.assertEqual(self.client.patch(self.branch_url(branch), {'name': 'X'}).status_code, 403)
        self.assertEqual(self.client.delete(self.brand_url(brand)).status_code, 403)

    def test_manager_changes_but_only_admin_deletes(self):
        brand = Brand.objects.create(organization=self.org, name='B')
        branch = Branch.objects.create(organization=self.org, name='Site')
        self.as_user(User.objects.create_user(
            email='manager@acme.com', password=PASSWORD, organization=self.org, role=Role.objects.get(key='manager')))
        self.assertEqual(self.client.post(self.brands_url(), {'name': 'X'}).status_code, 201)
        self.assertEqual(self.client.patch(self.branch_url(branch), {'name': 'Y'}).status_code, 200)
        self.assertEqual(self.client.delete(self.branch_url(branch)).status_code, 403)
        self.assertEqual(self.client.delete(self.brand_url(brand)).status_code, 403)
        self.as_user(self.admin)
        self.assertEqual(self.client.delete(self.branch_url(branch)).status_code, 204)
        self.assertEqual(self.client.delete(self.brand_url(brand)).status_code, 204)


class DetailFieldTests(BrandBranchTestCase):
    """Franchise details on brands; location, schedule and staffing on branches."""

    def post_branch(self, **fields):
        return self.client.post(self.branches_url(), {'name': 'Site', **fields}, format='json')

    def test_brand_franchise_details(self):
        response = self.client.post(self.brands_url(), {
            'name': 'B', 'code': 'BRD-1', 'contact_email': 'f@b.com', 'territory': 'Central',
            'contract_start_date': '2027-01-01', 'contract_end_date': '2028-01-01', 'royalty_percentage': '7.50',
        })
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['royalty_percentage'], '7.50')
        self.assertEqual(response.data['branch_count'], 0)

    def test_brand_contract_end_before_start_is_400(self):
        response = self.client.post(self.brands_url(), {
            'name': 'B', 'contract_start_date': '2027-01-01', 'contract_end_date': '2026-01-01',
        })
        self.assertEqual(response.status_code, 400)
        self.assertIn('contract_end_date', response.data['errors'])
        # Also checked when only one date changes on an existing brand.
        brand = Brand.objects.create(organization=self.org, name='C', contract_start_date='2027-01-01')
        response = self.client.patch(self.brand_url(brand), {'contract_end_date': '2026-01-01'})
        self.assertEqual(response.status_code, 400)

    def test_brand_royalty_over_100_is_400(self):
        response = self.client.post(self.brands_url(), {'name': 'B', 'royalty_percentage': '101'})
        self.assertIn('royalty_percentage', response.data['errors'])

    def test_branch_full_details(self):
        response = self.post_branch(
            branch_type='residential', manager=self.admin.id, state='Riyadh', zip_code='12345',
            latitude='24.71360000', longitude='46.67530000', capacity='5000', number_of_employees=120,
            opening_hours={'sunday': {'open': '07:00', 'close': '18:00'}, 'friday': 'closed'},
            holiday_schedule={'2027-03-20': 'Eid al-Fitr'},
            shifts=[{'name': 'Night', 'start': '18:00', 'end': '06:00'}],
            key_roles=[{'name': 'Safety officer', 'person': 'Omar Ali'}],
            services_available=['first aid'],
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['manager'], self.admin.id)
        self.assertEqual(response.data['manager_name'], self.admin.email)
        self.assertEqual(response.data['opening_hours']['friday'], 'closed')
        self.assertEqual(response.data['effective_time_zone'], 'Asia/Riyadh')

    def test_branch_time_zone_overrides_the_organization(self):
        self.assertEqual(self.org.time_zone, 'Asia/Riyadh')
        response = self.post_branch(time_zone='Asia/Dubai')
        self.assertEqual(response.data['effective_time_zone'], 'Asia/Dubai')
        self.assertIn('time_zone', self.post_branch(name='Other', time_zone='Mars/Base').data['errors'])

    def test_manager_must_be_in_the_organization(self):
        outsider = User.objects.create_user(email='x@other.com', password=PASSWORD, organization=self.other_org)
        self.assertIn('manager', self.post_branch(manager=outsider.id).data['errors'])

    def test_bad_schedules_are_400(self):
        bad = {
            'opening_hours': {'funday': 'closed'},
            'holiday_schedule': {'tomorrow': 'Party'},
            'shifts': [{'name': 'Day', 'start': '7am', 'end': '17:00'}],
            'key_roles': [{'name': 'Officer'}],
            'services_available': [''],
            'latitude': '91',
        }
        for field, value in bad.items():
            with self.subTest(field=field):
                response = self.post_branch(**{field: value})
                self.assertEqual(response.status_code, 400, response.data)
                self.assertIn(field, response.data['errors'])

    def test_same_open_and_close_is_400(self):
        response = self.post_branch(opening_hours={'monday': {'open': '07:00', 'close': '07:00'}})
        self.assertIn('opening_hours', response.data['errors'])


class BranchEdgeSettingsTests(BrandBranchTestCase):
    def setUp(self):
        super().setUp()
        self.branch = Branch.objects.create(organization=self.org, name='Site')
        self.url = reverse('branch-detail', args=[self.org.id, self.branch.uuid])

    def test_special_hours_checks(self):
        ramadan = {'name': 'Ramadan', 'from': '2027-02-08', 'to': '2027-03-09', 'open': '09:00', 'close': '15:00'}
        backwards = {**ramadan, 'name': 'Back', 'from': '2027-05-02', 'to': '2027-05-01'}
        overlap = {**ramadan, 'name': 'Eid week', 'from': '2027-03-08', 'to': '2027-03-12'}
        for bad in ([backwards], [ramadan, overlap], [{**ramadan, 'open': '9am'}]):
            self.assertIn('special_hours', self.client.patch(self.url, {'special_hours': bad}).data['errors'])
        response = self.client.patch(self.url, {'special_hours': [ramadan]})
        self.assertEqual(response.data['special_hours'], [ramadan])

    def test_only_a_super_admin_changes_shadow_mode(self):
        until = '2030-01-01T00:00:00Z'
        self.assertIn('shadow_until', self.client.patch(self.url, {'shadow_until': until}).data['errors'])
        self.as_user(User.objects.create_superuser(email='root@site.com', password=PASSWORD))
        response = self.client.patch(self.url, {'shadow_until': until})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data['shadow_mode'])
        role = Role.objects.create(key='site-editor', name='Site editor')
        role.permissions.set(Permission.objects.filter(code__in=['site::Read', 'site::Update']))
        editor = User.objects.create_user(email='ed@acme.com', password=PASSWORD, organization=self.org, role=role)
        self.as_user(editor)
        self.assertIn('shadow_until', self.client.patch(self.url, {'shadow_until': None}).data['errors'])
        self.assertEqual(self.client.patch(self.url, {'shadow_until': until, 'city': 'Riyadh'}).status_code, 200)


class TrialDateTests(BrandBranchTestCase):
    def setUp(self):
        super().setUp()
        self.branch = Branch.objects.create(organization=self.org, name='Site')
        self.url = self.branch_url(self.branch)
        self.as_user(User.objects.create_superuser(email='root@site.com', password=PASSWORD))

    def days(self, count):
        return (timezone.now() + timedelta(days=count)).isoformat()

    def save(self, **dates):
        return self.client.patch(self.url, dates, format='json')

    def test_modes_follow_the_dates(self):
        for start, end, expected in [(-1, 1, True), (1, 2, False), (-2, -1, False)]:
            data = self.save(shadow_from=self.days(start), shadow_until=self.days(end)).data
            self.assertEqual(data['shadow_mode'], expected, (start, end))
        self.save(shadow_until=None)
        for start, end, expected in [(-1, 1, True), (1, 2, False), (-2, -1, False)]:
            data = self.save(pilot_from=self.days(start), pilot_until=self.days(end)).data
            self.assertEqual(data['pilot_mode'], expected, (start, end))

    def test_no_start_date_begins_at_once_and_stopping_clears_both(self):
        data = self.save(shadow_until=self.days(1)).data
        self.assertEqual((data['shadow_mode'], data['shadow_week'], data['shadow_total_weeks']), (True, 1, 1))
        self.assertIsNotNone(data['shadow_from'])
        self.save(shadow_from=self.days(1), shadow_until=self.days(2))
        data = self.save(shadow_until=None).data
        self.assertEqual((data['shadow_from'], data['shadow_until'], data['shadow_mode']), (None, None, False))
        self.save(pilot_from=self.days(1), pilot_until=self.days(2))
        data = self.save(pilot_from=None).data
        self.assertEqual((data['pilot_from'], data['pilot_until'], data['pilot_mode']), (None, None, False))

    def test_wrong_dates_are_400(self):
        for dates, field in [
            ({'pilot_until': 5}, 'pilot_from'),
            ({'pilot_from': 5, 'pilot_until': 4}, 'pilot_until'),
            ({'shadow_from': 5}, 'shadow_until'),
            ({'shadow_from': 5, 'shadow_until': 4}, 'shadow_until'),
            ({'pilot_from': 2, 'pilot_until': 9, 'shadow_from': 1, 'shadow_until': 5}, 'shadow_from'),
            ({'pilot_from': 2, 'pilot_until': 60, 'shadow_from': 16, 'shadow_until': 40}, 'shadow_from'),
            ({'pilot_from': 2, 'pilot_until': 60, 'shadow_from': 31, 'shadow_until': 61}, 'shadow_until'),
        ]:
            response = self.save(**{name: self.days(count) for name, count in dates.items()})
            self.assertEqual(response.status_code, 400, dates)
            self.assertEqual(set(response.data['errors']), {field}, dates)

    def test_stopping_shadow_mode_in_a_pilot_makes_alerts_live(self):
        now = timezone.now()
        dates = {'pilot_from': now - timedelta(days=36), 'pilot_until': now + timedelta(days=62),
                 'shadow_from': now - timedelta(days=8), 'shadow_until': now + timedelta(days=20)}
        Branch.objects.filter(pk=self.branch.pk).update(**dates)
        data = self.save(shadow_until=None).data
        self.assertEqual((data['pilot_stage'], data['shadow_mode']), ('live', False))
        self.assertIsNotNone(data['shadow_until'])
        Branch.objects.filter(pk=self.branch.pk).update(**{**dates, 'shadow_from': now + timedelta(days=1)})
        data = self.save(shadow_until=None).data
        self.assertEqual((data['pilot_stage'], data['shadow_until']), ('setup', None))

    def test_only_a_super_admin_sets_them(self):
        self.as_user(self.owner)
        for field in ('pilot_from', 'pilot_until', 'shadow_from', 'shadow_until'):
            self.assertIn(field, self.save(**{field: self.days(1)}).data['errors'])
        self.assertEqual(self.save(city='Riyadh').status_code, 200)

    def test_weeks_and_stage(self):
        for pilot, shadow, expected in [
            ((1, 99), (29, 57), (None, 14, 'not_started', None, 4)),
            ((-1, 97), (27, 55), (1, 14, 'setup', None, 4)),
            ((-36, 62), (-8, 20), (6, 14, 'shadow', 2, 4)),
            ((-60, 38), (-32, -4), (9, 14, 'live', None, 4)),
            ((-99, -1), (-71, -43), (None, 14, 'finished', None, 4)),
        ]:
            now = timezone.now()
            dates = [now + timedelta(days=count) for count in (*pilot, *shadow)]
            Branch.objects.filter(pk=self.branch.pk).update(
                pilot_from=dates[0], pilot_until=dates[1], shadow_from=dates[2], shadow_until=dates[3])
            data = self.client.get(self.url).data
            self.assertEqual(tuple(data[field] for field in (
                'pilot_week', 'pilot_total_weeks', 'pilot_stage', 'shadow_week', 'shadow_total_weeks')), expected)

    def test_starting_again_after_the_end_counts_from_week_one(self):
        now = timezone.now()
        Branch.objects.filter(pk=self.branch.pk).update(
            shadow_from=now - timedelta(days=60), shadow_until=now - timedelta(days=30))
        self.assertEqual(self.save(shadow_until=self.days(7)).data['shadow_week'], 1)

    def test_shadow_mode_cannot_start_now_before_a_later_pilot(self):
        self.save(pilot_from=self.days(5), pilot_until=self.days(50))
        self.assertIn('shadow_from', self.save(shadow_until=self.days(20)).data['errors'])

    def test_a_clock_change_does_not_add_a_week(self):
        Branch.objects.filter(pk=self.branch.pk).update(time_zone='Europe/London')
        data = self.save(pilot_from='2027-10-24T00:00:00+01:00', pilot_until='2027-11-07T00:00:00+00:00').data
        self.assertEqual(data['pilot_total_weeks'], 2)

    def test_with_a_pilot_shadow_mode_starts_only_from_week_five(self):
        pilot = {'pilot_from': '2027-01-03T00:00:00+03:00', 'pilot_until': '2027-04-11T00:00:00+03:00'}
        self.assertEqual(self.save(**pilot).status_code, 200)
        until = '2027-02-28T00:00:00+03:00'
        response = self.save(shadow_from='2027-01-30T00:00:00+03:00', shadow_until=until)
        self.assertEqual(response.data['errors'], {
            'shadow_from': ['With a pilot, shadow mode can start only from week 5 (31 Jan 2027).']})
        self.assertEqual(self.save(shadow_from='2027-01-31T00:00:00+03:00', shadow_until=until).status_code, 200)
        self.assertIn('shadow_from', self.save(pilot_from='2027-01-10T00:00:00+03:00').data['errors'])

    def test_without_a_pilot_shadow_mode_starts_any_time(self):
        self.assertEqual(self.save(shadow_from=self.days(1), shadow_until=self.days(9)).status_code, 200)
        self.assertIn('shadow_from', self.save(pilot_from=self.days(0), pilot_until=self.days(98)).data['errors'])

    def test_an_ended_shadow_mode_does_not_block_a_new_pilot(self):
        self.save(shadow_from=self.days(-9), shadow_until=self.days(-2))
        self.assertEqual(self.save(pilot_from=self.days(1), pilot_until=self.days(99)).status_code, 200)
