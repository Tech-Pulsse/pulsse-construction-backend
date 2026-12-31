from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Role, User
from apps.cameras.models import Camera, Zone
from apps.edge.tests import EdgeBoxTestCase
from apps.organizations.models import Branch, Section
from apps.organizations.test_brand_branch import PASSWORD

SQUARE = [[0.1, 0.1], [0.5, 0.1], [0.5, 0.5], [0.1, 0.5]]
LINE = [[0.02, 0.93], [0.98, 0.93]]


class EdgeConfigTestCase(EdgeBoxTestCase):
    def setUp(self):
        super().setUp()
        self.box, data = self.add_box()
        self.token = data['token']
        self.section = Section.objects.create(branch=self.branch, name='Gate')
        self.camera = Camera.objects.create(
            branch=self.branch, section=self.section, name='Main gate', is_main_entrance=True,
            stream_url='rtsps://u:p@10.0.0.21:322/stream1')

    def version(self):
        return Branch.objects.get(pk=self.branch.pk).config_version

    def pull(self, version=None):
        self.client.force_authenticate(None)
        self.as_box(self.token)
        params = {} if version is None else {'version': version}
        response = self.client.get(reverse('edge-config'), params)
        self.client.credentials()
        self.as_user(self.owner)
        return response


class EdgeConfigTests(EdgeConfigTestCase):
    def test_full_config(self):
        Zone.objects.create(camera=self.camera, name='Gate line', zone_type='count_line', points=LINE,
                            in_side='right', services=['people_count'], is_outdoor=True)
        Zone.objects.create(camera=self.camera, name='Old', zone_type='work', points=SQUARE, is_active=False)
        crane_cam = Camera.objects.create(branch=self.branch, name='Tower crane', is_active=False)
        Zone.objects.create(camera=crane_cam, name='Drop area', zone_type='crane', points=SQUARE, services=['ppe'],
                            crane_name='Tower crane 1')
        Camera.objects.create(branch=Branch.objects.create(organization=self.org, name='Other site'), name='X')
        until = timezone.now() + timedelta(days=7)
        Branch.objects.filter(pk=self.branch.pk).update(shadow_until=until)

        response = self.pull()
        self.assertEqual(response.status_code, 200, response.data)
        data = response.data
        self.assertTrue(data['changed'])
        self.assertEqual(data['version'], self.version())
        self.assertEqual(data['box']['location_id'], str(self.branch.uuid))
        self.assertEqual(data['box']['box_name'], 'Box 1')
        self.assertTrue(data['shadow_mode']['enabled'])
        self.assertTrue(data['shadow_mode']['until'].endswith('+03:00'))  # site time, Asia/Riyadh
        hours = data['work_hours']
        self.assertEqual((hours['source'], hours['time_zone']), ('default', 'Asia/Riyadh'))
        self.assertEqual(hours['opening_hours']['friday'], 'closed')

        cameras = {c['name']: c for c in data['cameras']}
        self.assertEqual(set(cameras), {'Main gate', 'Tower crane'})  # off cameras too, not other sites
        gate = cameras['Main gate']
        self.assertEqual((gate['section'], gate['stream_url'], gate['is_main_entrance']),
                         ('Gate', 'rtsps://u:p@10.0.0.21:322/stream1', True))
        self.assertEqual([z['name'] for z in gate['zones']], ['Gate line'])  # inactive zones left out
        self.assertEqual(gate['zones'][0]['in_side'], 'right')
        self.assertNotIn('crane', gate['zones'][0])
        crane = cameras['Tower crane']
        self.assertFalse(crane['is_active'])
        self.assertEqual(crane['zones'][0]['crane'],
                         {'name': 'Tower crane 1', 'lift_on': False, 'changed_at': None, 'changed_by': None})
        self.assertNotIn('in_side', crane['zones'][0])

    def test_not_changed_when_the_box_has_the_version(self):
        version = self.version()
        self.assertEqual(self.pull(version).data, {'changed': False, 'version': version})
        self.assertTrue(self.pull(version - 1).data['changed'])
        self.assertTrue(self.pull('junk').data['changed'])

    def test_branch_hours_and_special_hours_are_sent(self):
        hours = {'saturday': {'open': '07:00', 'close': '18:00'}, 'friday': 'closed'}
        special = [{'name': 'Ramadan', 'from': '2027-02-08', 'to': '2027-03-09', 'open': '09:00', 'close': '15:00'}]
        response = self.client.patch(reverse('branch-detail', args=[self.org.id, self.branch.uuid]), {
            'opening_hours': hours, 'holiday_schedule': {'2027-02-22': 'Founding Day'}, 'special_hours': special})
        self.assertEqual(response.status_code, 200, response.data)
        work = self.pull().data['work_hours']
        self.assertEqual((work['source'], work['opening_hours'], work['special_hours']), ('branch', hours, special))
        self.assertEqual(work['holidays'], {'2027-02-22': 'Founding Day'})

    def test_organization_hours_are_sent_until_the_branch_has_its_own(self):
        company = {'sunday': {'open': '08:00', 'close': '17:00'}, 'friday': 'closed'}
        own = {'sunday': {'open': '06:00', 'close': '14:00'}}
        with_own_hours = Branch.objects.create(organization=self.org, name='Own hours', opening_hours=own)
        before = self.version()
        response = self.client.patch(reverse('organization-detail', args=[self.org.id]), {'opening_hours': company})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertGreater(self.version(), before)
        version = with_own_hours.config_version
        with_own_hours.refresh_from_db()
        self.assertEqual(with_own_hours.config_version, version)
        work = self.pull().data['work_hours']
        self.assertEqual((work['source'], work['opening_hours']), ('organization', company))

        self.client.patch(reverse('branch-detail', args=[self.org.id, self.branch.uuid]), {'opening_hours': own})
        work = self.pull().data['work_hours']
        self.assertEqual((work['source'], work['opening_hours']), ('branch', own))

    def test_users_cannot_call_it(self):
        self.assertEqual(self.client.get(reverse('edge-config')).status_code, 403)


class ConfigVersionTests(EdgeConfigTestCase):
    def assertRaised(self, action, raised=True):
        before = self.version()
        action()
        self.assertEqual(self.version() > before, raised, action.__name__ if hasattr(action, '__name__') else '')

    def test_camera_changes_raise_it_but_status_reports_do_not(self):
        cameras_url = reverse('camera-list', args=[self.org.id])
        self.assertRaised(lambda: self.client.post(cameras_url, {'name': 'New', 'branch': str(self.branch.uuid)}))
        url = reverse('camera-detail', args=[self.org.id, self.camera.uuid])
        self.assertRaised(lambda: self.client.patch(url, {'is_active': False}))
        self.assertRaised(lambda: self.client.post(
            reverse('camera-rotate-stream-token', args=[self.org.id, self.camera.uuid])), raised=False)

        def box_reports_status():
            self.as_box(self.token)
            self.client.post(reverse('edge-camera-status', args=[self.camera.uuid]), {'stream_status': 'active'})
            self.client.credentials()
        self.assertRaised(box_reports_status, raised=False)
        self.assertRaised(lambda: self.pull(), raised=False)  # last_seen_at
        self.assertRaised(lambda: self.client.delete(url))

    def test_moving_a_camera_raises_both_sites(self):
        other = Branch.objects.create(organization=self.org, name='Site 2')
        before_other = other.config_version
        self.assertRaised(lambda: self.client.patch(reverse('camera-detail', args=[self.org.id, self.camera.uuid]),
                                                    {'branch': str(other.uuid), 'section': None}))
        other.refresh_from_db()
        self.assertGreater(other.config_version, before_other)

    def test_zone_changes_raise_it(self):
        zones_url = reverse('zone-list', args=[self.org.id, self.camera.uuid])
        self.assertRaised(lambda: self.client.post(zones_url, {'name': 'Pit', 'zone_type': 'danger',
                                                               'points': SQUARE}))
        zone = Zone.objects.get(name='Pit')
        url = reverse('zone-detail', args=[self.org.id, self.camera.uuid, zone.uuid])
        self.assertRaised(lambda: self.client.patch(url, {'services': ['ppe']}))
        self.assertRaised(lambda: self.client.post(reverse('zone-bulk-save', args=[self.org.id, self.camera.uuid]),
                                                   {'zones': []}))

    def test_branch_section_and_organization_changes(self):
        branch_url = reverse('branch-detail', args=[self.org.id, self.branch.uuid])
        self.assertRaised(lambda: self.client.patch(branch_url, {'time_zone': 'Asia/Dubai'}))
        self.assertRaised(lambda: self.client.patch(branch_url, {'address': 'King Fahd Rd'}), raised=False)
        section_url = reverse('section-detail', args=[self.org.id, self.section.uuid])
        self.assertRaised(lambda: self.client.patch(section_url, {'description': 'x'}), raised=False)
        self.assertRaised(lambda: self.client.patch(section_url, {'name': 'Main gate area'}))
        self.assertRaised(lambda: self.client.delete(section_url))
        self.assertRaised(lambda: self.client.patch(branch_url, {'time_zone': ''}))
        self.assertRaised(lambda: self.client.patch(reverse('organization-detail', args=[self.org.id]),
                                                    {'time_zone': 'Asia/Dubai'}))

    def test_a_stale_branch_save_does_not_undo_a_raise(self):
        stale = Branch.objects.get(pk=self.branch.pk)
        Camera.objects.create(branch=self.branch, name='Raises it')
        raised = self.version()
        stale.address = 'Somewhere'
        stale.save()
        self.assertEqual(self.version(), raised)


class CraneLiftTests(EdgeConfigTestCase):
    def setUp(self):
        super().setUp()
        self.crane = Zone.objects.create(camera=self.camera, name='Drop area', zone_type='crane', points=SQUARE)
        self.url = reverse('zone-lift', args=[self.org.id, self.camera.uuid, self.crane.uuid])
        manager_role = Role.objects.get(key='manager')
        self.manager = User.objects.create_user(email='sup@acme.com', password=PASSWORD, organization=self.org,
                                                role=manager_role)

    def test_supervisor_switches_and_the_box_sees_it(self):
        self.as_user(self.manager)
        version = self.version()
        response = self.client.post(self.url, {'lift_on': True})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data['lift_on'])
        self.assertEqual(response.data['lift_changed_by'], self.manager.id)
        self.assertGreater(self.version(), version)
        crane = self.pull(version).data['cameras'][0]['zones'][0]['crane']
        self.assertEqual((crane['lift_on'], crane['changed_by']), (True, 'manager'))
        self.assertIsNotNone(crane['changed_at'])

    def test_refusals(self):
        self.as_user(self.viewer)
        self.assertEqual(self.client.post(self.url, {'lift_on': True}).status_code, 403)
        self.as_user(self.owner)
        self.assertIn('lift_on', self.client.post(self.url, {}).data['errors'])
        work = Zone.objects.create(camera=self.camera, name='Yard', zone_type='work', points=SQUARE)
        response = self.client.post(reverse('zone-lift', args=[self.org.id, self.camera.uuid, work.uuid]),
                                    {'lift_on': True})
        self.assertEqual(response.status_code, 409)

    def test_lift_is_read_only_on_the_zone_and_cleared_when_not_a_crane(self):
        url = reverse('zone-detail', args=[self.org.id, self.camera.uuid, self.crane.uuid])
        self.client.patch(url, {'lift_on': True, 'crane_name': 'Crane 1'})
        self.crane.refresh_from_db()
        self.assertEqual((self.crane.lift_on, self.crane.crane_name), (False, 'Crane 1'))
        Zone.objects.filter(pk=self.crane.pk).update(lift_on=True)
        response = self.client.patch(url, {'zone_type': 'work'})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual((response.data['lift_on'], response.data['crane_name']), (False, ''))
