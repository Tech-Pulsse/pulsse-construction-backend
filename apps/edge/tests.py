from io import StringIO

from django.core.management import call_command
from django.urls import reverse

from apps.cameras.models import Camera, Zone
from apps.edge.models import EdgeBox, hash_token
from apps.organizations.models import Branch
from apps.organizations.test_brand_branch import BrandBranchTestCase


class EdgeBoxTestCase(BrandBranchTestCase):
    def setUp(self):
        super().setUp()
        self.branch = Branch.objects.create(organization=self.org, name='Site')
        self.list_url = reverse('edge-box-list', args=[self.org.id])

    def add_box(self, name='Box 1'):
        response = self.client.post(self.list_url, {'name': name, 'branch': str(self.branch.uuid)})
        self.assertEqual(response.status_code, 201, response.data)
        return EdgeBox.objects.get(uuid=response.data['uuid']), response.data

    def as_box(self, token):
        self.client.force_authenticate(None)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')

    def detail_url(self, box):
        return reverse('edge-box-detail', args=[self.org.id, box.uuid])


class EdgeBoxManagementTests(EdgeBoxTestCase):
    def test_create_shows_the_token_once(self):
        box, data = self.add_box()
        token = data['token']
        self.assertTrue(token.startswith('box_'))
        self.assertEqual(data['box_env'], {
            'API_BASE_URL': 'http://testserver',
            'ORGANIZATION_ID': str(self.org.id),
            'LOCATION_ID': str(self.branch.uuid),
            'API_TOKEN': token,
        })
        self.assertEqual(box.token_hash, hash_token(token))
        self.assertNotIn(token, str(EdgeBox.objects.values().first()))  # only the hash is stored
        self.assertNotIn(token, str(self.client.get(self.list_url).data))
        self.assertNotIn('token', self.client.get(self.detail_url(box)).data)
        self.assertEqual(data['created_by'], self.owner.id)

    def test_rotate_replaces_the_token(self):
        box, data = self.add_box()
        response = self.client.post(reverse('edge-box-rotate-token', args=[self.org.id, box.uuid]))
        self.assertEqual(response.status_code, 200, response.data)
        self.assertNotEqual(response.data['token'], data['token'])
        self.assertIsNotNone(response.data['token_rotated_at'])
        self.as_box(data['token'])
        self.assertEqual(self.client.get(reverse('edge-me')).status_code, 401)
        self.as_box(response.data['token'])
        self.assertEqual(self.client.get(reverse('edge-me')).status_code, 200)

    def test_name_unique_per_branch(self):
        self.add_box('Box 1')
        response = self.client.post(self.list_url, {'name': 'box 1', 'branch': str(self.branch.uuid)})
        self.assertIn('name', response.data['errors'])

    def test_access(self):
        box, _ = self.add_box()
        foreign = Branch.objects.create(organization=self.other_org, name='Theirs')
        response = self.client.post(self.list_url, {'name': 'X', 'branch': str(foreign.uuid)})
        self.assertIn('branch', response.data['errors'])
        self.assertEqual(self.client.get(reverse('edge-box-list', args=[self.other_org.id])).status_code, 404)
        self.as_user(self.viewer)
        self.assertEqual(self.client.get(self.detail_url(box)).status_code, 200)
        self.assertEqual(self.client.post(self.list_url, {'name': 'X', 'branch': str(self.branch.uuid)}).status_code,
                         403)
        self.assertEqual(
            self.client.post(reverse('edge-box-rotate-token', args=[self.org.id, box.uuid])).status_code, 403)

    def test_branch_with_a_box_cannot_be_deleted(self):
        self.add_box()
        response = self.client.delete(reverse('branch-detail', args=[self.org.id, self.branch.uuid]))
        self.assertEqual(response.status_code, 409)

    def test_command_prints_the_env(self):
        out = StringIO()
        call_command('create_box_token', str(self.branch.uuid), '--name', 'Gate box', stdout=out)
        self.assertIn(f'LOCATION_ID={self.branch.uuid}', out.getvalue())
        token = next(line.split('=', 1)[1] for line in out.getvalue().splitlines() if line.startswith('API_TOKEN='))
        self.assertTrue(EdgeBox.objects.filter(token_hash=hash_token(token)).exists())


class EdgeBoxAuthTests(EdgeBoxTestCase):
    def test_box_token_opens_edge_me(self):
        box, data = self.add_box()
        self.as_box(data['token'])
        response = self.client.get(reverse('edge-me'))
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['organization_id'], str(self.org.id))
        self.assertEqual(response.data['location_id'], self.branch.uuid)
        self.assertEqual(response.data['time_zone'], 'Asia/Riyadh')
        box.refresh_from_db()
        self.assertIsNotNone(box.last_seen_at)

    def test_wrong_or_missing_token_is_401(self):
        self.as_box('box_not-a-real-token')
        self.assertEqual(self.client.get(reverse('edge-me')).data['code'], 'box_token_invalid')
        self.client.credentials()
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(reverse('edge-me')).status_code, 401)

    def test_inactive_box_site_or_organization_is_refused(self):
        box, data = self.add_box()
        for obj in (box, self.branch, self.org):
            with self.subTest(type(obj).__name__):
                obj.is_active = False
                obj.save()
                self.as_box(data['token'])
                response = self.client.get(reverse('edge-me'))
                self.assertEqual(response.status_code, 403)  # right token, inactive: stop, do not retry
                self.assertEqual(response.data['code'], 'box_inactive')
                obj.is_active = True
                obj.save()

    def test_user_token_cannot_call_edge_and_box_token_cannot_call_user_api(self):
        _, data = self.add_box()
        access = self.client.post(reverse('auth-login'), {'email': self.owner.email, 'password': 'Strong-pass-123'},
                                  format='json').data['access']
        self.as_box(access)  # a user's JWT on an edge endpoint
        self.assertEqual(self.client.get(reverse('edge-me')).status_code, 401)
        self.as_box(data['token'])  # a box token on a user endpoint
        self.assertEqual(self.client.get(reverse('branch-list', args=[self.org.id])).status_code, 401)


class EdgeCameraTests(EdgeBoxTestCase):
    def setUp(self):
        super().setUp()
        _, data = self.add_box()
        self.token = data['token']
        self.camera = Camera.objects.create(branch=self.branch, name='Gate', stream_url='rtsp://u:p@10.0.0.5/s1')
        Zone.objects.create(camera=self.camera, name='Pit', zone_type='danger', points=[[0, 0], [1, 0], [1, 1]])
        Zone.objects.create(camera=self.camera, name='Old', zone_type='work', points=[[0, 0], [1, 0], [1, 1]],
                            is_active=False)
        Camera.objects.create(branch=self.branch, name='Off', is_active=False)
        Camera.objects.create(branch=Branch.objects.create(organization=self.org, name='Site 2'), name='Elsewhere')

    def test_box_lists_its_sites_active_cameras_with_stream_url_and_zones(self):
        self.as_box(self.token)
        response = self.client.get(reverse('edge-camera-list'))
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual([c['name'] for c in response.data], ['Gate'])
        self.assertEqual(response.data[0]['stream_url'], 'rtsp://u:p@10.0.0.5/s1')
        self.assertEqual([z['name'] for z in response.data[0]['zones']], ['Pit'])

    def test_box_reports_stream_status(self):
        self.as_box(self.token)
        url = reverse('edge-camera-status', args=[self.camera.uuid])
        response = self.client.post(url, {'stream_status': 'active'})
        self.assertEqual(response.status_code, 200, response.data)
        self.camera.refresh_from_db()
        self.assertEqual(self.camera.stream_status, 'active')
        self.assertIsNotNone(self.camera.stream_status_at)
        self.assertIn('stream_status', self.client.post(url, {'stream_status': 'flying'}).data['errors'])

    def test_box_cannot_touch_another_sites_camera_and_users_cannot_call(self):
        elsewhere = Camera.objects.get(name='Elsewhere')
        self.as_box(self.token)
        response = self.client.post(reverse('edge-camera-status', args=[elsewhere.uuid]), {'stream_status': 'active'})
        self.assertEqual(response.status_code, 404)
        self.client.credentials()
        self.as_user(self.owner)
        self.assertEqual(self.client.get(reverse('edge-camera-list')).status_code, 403)
