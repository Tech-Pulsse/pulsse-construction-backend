import jwt
from django.test import override_settings
from django.urls import reverse

from apps.cameras.helpers.stream_token import decode_stream_token
from apps.cameras.models import Camera, Zone
from apps.organizations.models import Branch, Section
from apps.organizations.test_brand_branch import BrandBranchTestCase

SQUARE = [[0.1, 0.1], [0.5, 0.1], [0.5, 0.5], [0.1, 0.5]]


class CameraTestCase(BrandBranchTestCase):
    def setUp(self):
        super().setUp()
        self.branch = Branch.objects.create(organization=self.org, name='Site')
        self.section = Section.objects.create(branch=self.branch, name='Tower A')
        self.cameras_url = reverse('camera-list', args=[self.org.id])

    def camera_url(self, camera):
        return reverse('camera-detail', args=[self.org.id, camera.uuid])

    def zones_url(self, camera, org=None):
        return reverse('zone-list', args=[(org or self.org).id, camera.uuid])

    def zone_url(self, zone):
        return reverse('zone-detail', args=[self.org.id, zone.camera.uuid, zone.uuid])


class CameraTests(CameraTestCase):
    def test_create_hides_the_stream_url(self):
        response = self.client.post(self.cameras_url, {
            'name': 'Gate', 'branch': str(self.branch.uuid), 'section': str(self.section.uuid),
            'stream_url': 'rtsp://user:secret@10.0.0.5/stream1', 'is_main_entrance': True,
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertNotIn('stream_url', response.data)
        self.assertTrue(response.data['has_stream_url'])
        self.assertEqual(response.data['zone_count'], 0)
        self.assertEqual(response.data['added_by'], self.owner.id)
        camera = Camera.objects.get(uuid=response.data['uuid'])
        self.assertEqual(camera.stream_url, 'rtsp://user:secret@10.0.0.5/stream1')
        self.assertNotIn('secret', str(self.client.get(self.camera_url(camera)).data))
        self.assertNotIn('secret', str(self.client.get(self.cameras_url).data))

    def test_bad_stream_url_is_400(self):
        response = self.client.post(self.cameras_url, {
            'name': 'Gate', 'branch': str(self.branch.uuid), 'stream_url': 'ftp://x',
        })
        self.assertIn('stream_url', response.data['errors'])

    def test_section_must_be_in_the_branch(self):
        other = Branch.objects.create(organization=self.org, name='Site 2')
        response = self.client.post(self.cameras_url, {
            'name': 'Gate', 'branch': str(other.uuid), 'section': str(self.section.uuid),
        })
        self.assertIn('section', response.data['errors'])
        # Moving a camera to another branch while it keeps its section is refused too.
        camera = Camera.objects.create(branch=self.branch, section=self.section, name='Cam')
        response = self.client.patch(self.camera_url(camera), {'branch': str(other.uuid)})
        self.assertIn('branch', response.data['errors'])
        response = self.client.patch(self.camera_url(camera), {'branch': str(other.uuid), 'section': None},
                                     format='json')
        self.assertEqual(response.status_code, 200, response.data)

    def test_name_unique_per_branch(self):
        Camera.objects.create(branch=self.branch, name='Gate')
        response = self.client.post(self.cameras_url, {'name': 'GATE', 'branch': str(self.branch.uuid)})
        self.assertIn('name', response.data['errors'])

    def test_filters(self):
        Camera.objects.create(branch=self.branch, section=self.section, name='A')
        Camera.objects.create(branch=self.branch, name='B', is_active=False)
        self.assertEqual(self.client.get(self.cameras_url).data['count'], 2)
        self.assertEqual(self.client.get(self.cameras_url, {'section': str(self.section.uuid)}).data['count'], 1)
        self.assertEqual(self.client.get(self.cameras_url, {'is_active': 'false'}).data['count'], 1)

    def test_other_organization_is_404_and_viewer_cannot_add(self):
        foreign = Camera.objects.create(branch=Branch.objects.create(organization=self.other_org, name='T'), name='C')
        self.assertEqual(self.client.get(reverse('camera-detail', args=[self.org.id, foreign.uuid])).status_code, 404)
        self.as_user(self.viewer)
        self.assertEqual(self.client.get(self.cameras_url).status_code, 200)
        self.assertEqual(self.client.post(self.cameras_url, {'name': 'X', 'branch': str(self.branch.uuid)}).status_code,
                         403)


class ZoneTests(CameraTestCase):
    def setUp(self):
        super().setUp()
        self.camera = Camera.objects.create(branch=self.branch, name='Cam')

    def post_zone(self, **fields):
        body = {'name': 'Pit', 'zone_type': 'danger', 'points': SQUARE, **fields}
        return self.client.post(self.zones_url(self.camera), body, format='json')

    def test_draw_list_update_delete(self):
        response = self.post_zone()
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['in_side'], '')
        self.assertEqual(len(self.client.get(self.zones_url(self.camera)).data), 1)
        zone = Zone.objects.get(uuid=response.data['uuid'])
        moved = [[0.2, 0.2], [0.6, 0.2], [0.6, 0.6]]
        response = self.client.patch(self.zone_url(zone), {'points': moved}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['points'], moved)
        self.assertEqual(self.client.delete(self.zone_url(zone)).status_code, 204)

    def test_count_line(self):
        response = self.post_zone(name='Gate line', zone_type='count_line', points=[[0.1, 0.5], [0.9, 0.5]],
                                  in_side='left')
        self.assertEqual(response.status_code, 201, response.data)
        missing_side = self.post_zone(name='L2', zone_type='count_line', points=[[0.1, 0.5], [0.9, 0.5]])
        self.assertIn('in_side', missing_side.data['errors'])

    def test_line_becoming_an_area_drops_its_side(self):
        zone = Zone.objects.create(camera=self.camera, name='L', zone_type='count_line',
                                   points=[[0.1, 0.5], [0.9, 0.5]], in_side='left')
        response = self.client.patch(self.zone_url(zone), {'zone_type': 'work', 'points': SQUARE}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['in_side'], '')

    def test_bad_shapes_are_400(self):
        cases = {
            'two points for an area': {'points': [[0.1, 0.1], [0.2, 0.2]]},
            'points on one line': {'points': [[0.1, 0.1], [0.2, 0.2], [0.3, 0.3]]},
            'outside the picture': {'points': [[0.1, 0.1], [1.5, 0.1], [0.5, 0.5]]},
            'not numbers': {'points': [['a', 0.1], [0.5, 0.1], [0.5, 0.5]]},
            'three points for a line': {'zone_type': 'count_line', 'in_side': 'left', 'points': SQUARE[:3]},
            'side on an area': {'in_side': 'left'},
            'unknown type': {'zone_type': 'lava'},
        }
        for label, fields in cases.items():
            with self.subTest(label):
                response = self.post_zone(**fields)
                self.assertEqual(response.status_code, 400, response.data)

    def test_name_unique_per_camera(self):
        self.post_zone()
        self.assertIn('name', self.post_zone(name='PIT').data['errors'])
        other = Camera.objects.create(branch=self.branch, name='Cam 2')
        body = {'name': 'Pit', 'zone_type': 'danger', 'points': SQUARE}
        self.assertEqual(self.client.post(self.zones_url(other), body, format='json').status_code, 201)

    def test_camera_of_another_organization_is_404(self):
        foreign = Camera.objects.create(branch=Branch.objects.create(organization=self.other_org, name='T'), name='C')
        self.assertEqual(self.client.get(self.zones_url(foreign)).status_code, 404)
        self.assertEqual(self.client.get(self.zones_url(foreign, org=self.other_org)).status_code, 404)

    def test_viewer_sees_zones_but_cannot_draw(self):
        self.as_user(self.viewer)
        self.assertEqual(self.client.get(self.zones_url(self.camera)).status_code, 200)
        self.assertEqual(self.post_zone().status_code, 403)

    def test_deleting_the_camera_deletes_its_zones(self):
        Zone.objects.create(camera=self.camera, name='Z', zone_type='work', points=SQUARE)
        self.assertEqual(self.client.delete(self.camera_url(self.camera)).status_code, 204)
        self.assertFalse(Zone.objects.exists())


STREAM_KEY = 'stream-test-key-long-enough-for-hs256-signing'


class CameraExtraTests(CameraTestCase):
    def test_new_camera_has_stream_fields_meta_and_added_by_name(self):
        response = self.client.post(self.cameras_url, {
            'name': 'Gate', 'branch': str(self.branch.uuid), 'meta': {'model': 'Hikvision', 'ip': '10.0.0.5'},
        })
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['stream_status'], 'inactive')
        self.assertEqual(response.data['stream_token_version'], 1)
        self.assertIsNotNone(response.data['stream_id'])
        self.assertNotEqual(response.data['stream_id'], response.data['uuid'])
        self.assertEqual(response.data['meta'], {'model': 'Hikvision', 'ip': '10.0.0.5'})
        self.assertEqual(response.data['added_by_name'], 'owner@acme.com')

    def test_stream_fields_are_read_only_and_meta_must_be_an_object(self):
        camera = Camera.objects.create(branch=self.branch, name='Gate')
        self.client.patch(self.camera_url(camera), {'stream_status': 'active', 'stream_token_version': 9})
        camera.refresh_from_db()
        self.assertEqual((camera.stream_status, camera.stream_token_version), ('inactive', 1))
        response = self.client.patch(self.camera_url(camera), {'meta': ['x']})
        self.assertIn('meta', response.data['errors'])

    def test_filter_by_stream_status_and_search_by_section(self):
        Camera.objects.create(branch=self.branch, section=self.section, name='A', stream_status='active')
        Camera.objects.create(branch=self.branch, name='B')
        self.assertEqual(self.client.get(self.cameras_url, {'stream_status': 'active'}).data['count'], 1)
        self.assertEqual(self.client.get(self.cameras_url, {'search': 'tower'}).data['count'], 1)


class CameraBulkDeleteTests(CameraTestCase):
    def setUp(self):
        super().setUp()
        self.url = reverse('camera-bulk-delete', args=[self.org.id])

    def test_deletes_only_this_organizations_cameras(self):
        a = Camera.objects.create(branch=self.branch, name='A')
        b = Camera.objects.create(branch=self.branch, name='B')
        Zone.objects.create(camera=a, name='Pit', zone_type='danger', points=SQUARE)
        foreign = Camera.objects.create(branch=Branch.objects.create(organization=self.other_org, name='T'), name='C')
        response = self.client.post(self.url, {'ids': [str(a.uuid), str(foreign.uuid), str(a.uuid)]})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['deleted_count'], 1)
        self.assertEqual(response.data['deleted_ids'], [a.uuid])
        self.assertEqual(response.data['not_found_ids'], [foreign.uuid])
        self.assertFalse(Camera.objects.filter(pk=a.pk).exists())
        self.assertFalse(Zone.objects.exists())
        self.assertTrue(Camera.objects.filter(pk__in=[b.pk, foreign.pk]).count() == 2)

    def test_bad_body_and_permission(self):
        self.assertIn('ids', self.client.post(self.url, {'ids': []}).data['errors'])
        response = self.client.post(self.url, {'ids': ['not-a-uuid']})
        self.assertIn('ids', response.data['errors'])
        self.assertTrue(response.data['message'].startswith('Ids: '), response.data['message'])
        self.as_user(self.viewer)  # viewer only reads cameras
        response = self.client.post(self.url, {'ids': [str(Camera.objects.create(branch=self.branch, name='A').uuid)]})
        self.assertEqual(response.status_code, 403)


@override_settings(
    STREAM_TOKEN_SIGNING_KEY=STREAM_KEY,
    STREAM_PLAYBACK_URL_TEMPLATE='https://stream.test/organization/{organization_id}/camera/{stream_id}/index.m3u8',
)
class StreamTokenTests(CameraTestCase):
    def setUp(self):
        super().setUp()
        self.camera = Camera.objects.create(branch=self.branch, name='Gate', stream_url='rtsp://10.0.0.5/s1')
        self.token_url = reverse('camera-stream-token', args=[self.org.id, self.camera.uuid])
        self.rotate_url = reverse('camera-rotate-stream-token', args=[self.org.id, self.camera.uuid])

    def test_viewer_gets_a_token_the_streaming_server_can_check(self):
        self.as_user(self.viewer)
        response = self.client.post(self.token_url, {'expires_in_minutes': 5})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['expires_in'], 300)
        self.assertEqual(response.data['token_version'], 1)
        self.assertEqual(
            response.data['playback_url'],
            f'https://stream.test/organization/{self.org.id}/camera/{self.camera.stream_id}/index.m3u8',
        )
        payload = jwt.decode(response.data['access_token'], STREAM_KEY, algorithms=['HS256'])
        self.assertEqual(payload['stream_id'], str(self.camera.stream_id))
        self.assertEqual(payload['user_id'], self.viewer.id)
        self.assertEqual(payload['type'], 'stream_access')

    def test_lifetime_limits_and_default(self):
        self.assertIn('expires_in_minutes', self.client.post(self.token_url, {'expires_in_minutes': 0}).data['errors'])
        self.assertIn('expires_in_minutes',
                      self.client.post(self.token_url, {'expires_in_minutes': 1441}).data['errors'])
        self.assertEqual(self.client.post(self.token_url).data['expires_in'], 60 * 60)

    def test_rotate_makes_old_tokens_fail(self):
        token = self.client.post(self.token_url).data['access_token']
        self.assertIsNotNone(decode_stream_token(token, self.camera))
        response = self.client.post(self.rotate_url)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['stream_token_version'], 2)
        self.camera.refresh_from_db()
        self.assertIsNone(decode_stream_token(token, self.camera))
        self.assertEqual(self.client.post(self.token_url).data['token_version'], 2)

    def test_api_jwt_is_not_a_stream_token_and_stream_token_is_not_an_api_jwt(self):
        token = self.client.post(self.token_url).data['access_token']
        self.assertIsNone(decode_stream_token('abc', self.camera))
        self.client.force_authenticate(None)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        self.assertEqual(self.client.get(self.cameras_url).status_code, 401)

    def test_refused_without_stream_url_inactive_or_permission(self):
        Camera.objects.filter(pk=self.camera.pk).update(stream_url='')
        self.assertEqual(self.client.post(self.token_url).status_code, 409)
        Camera.objects.filter(pk=self.camera.pk).update(stream_url='rtsp://x/1', is_active=False)
        self.assertEqual(self.client.post(self.token_url).status_code, 409)
        self.as_user(self.viewer)
        self.assertEqual(self.client.post(self.rotate_url).status_code, 403)

    def test_no_playback_url_when_not_set(self):
        with self.settings(STREAM_PLAYBACK_URL_TEMPLATE=''):
            self.assertIsNone(self.client.post(self.token_url).data['playback_url'])

    def test_other_organization_is_404(self):
        foreign = Camera.objects.create(
            branch=Branch.objects.create(organization=self.other_org, name='T'), name='C', stream_url='rtsp://x/1')
        url = reverse('camera-stream-token', args=[self.org.id, foreign.uuid])
        self.assertEqual(self.client.post(url).status_code, 404)


class CameraStatusTests(CameraTestCase):
    def test_three_states_and_filter(self):
        Camera.objects.create(branch=self.branch, name='Live', stream_status='active')
        Camera.objects.create(branch=self.branch, name='Down', stream_status='error')
        Camera.objects.create(branch=self.branch, name='Off', stream_status='active', is_active=False)
        rows = {c['name']: c['status'] for c in self.client.get(self.cameras_url).data['results']}
        self.assertEqual(rows, {'Live': 'active', 'Down': 'inactive', 'Off': 'off'})
        for state, name in [('active', 'Live'), ('inactive', 'Down'), ('off', 'Off')]:
            results = self.client.get(self.cameras_url, {'status': state}).data['results']
            self.assertEqual([c['name'] for c in results], [name])


LINE = [[0.1, 0.5], [0.9, 0.5]]


class ZoneServiceTests(CameraTestCase):
    def setUp(self):
        super().setUp()
        self.camera = Camera.objects.create(branch=self.branch, name='Cam')

    def post(self, **fields):
        body = {'name': 'Pit', 'zone_type': 'danger', 'points': SQUARE, **fields}
        return self.client.post(self.zones_url(self.camera), body)

    def test_area_and_line_services(self):
        response = self.post(services=['ppe', 'intrusion', 'ppe'])
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['services'], ['ppe', 'intrusion'])
        self.assertIn('services', self.post(name='A', services=['people_count']).data['errors'])
        self.assertIn('services', self.post(name='B', services=['magic']).data['errors'])
        line = self.post(name='Gate', zone_type='count_line', points=LINE, in_side='left', services=['people_count'])
        self.assertEqual(line.status_code, 201, line.data)
        self.assertIn('services', self.post(name='L2', zone_type='count_line', points=LINE, in_side='left',
                                            services=['ppe']).data['errors'])

    def test_changing_type_drops_services_that_no_longer_fit(self):
        zone = Zone.objects.create(camera=self.camera, name='Gate', zone_type='count_line', points=LINE,
                                   in_side='left', services=['people_count'])
        response = self.client.patch(self.zone_url(zone), {'zone_type': 'work', 'points': SQUARE})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['services'], [])


class ZoneBulkSaveTests(CameraTestCase):
    def setUp(self):
        super().setUp()
        self.camera = Camera.objects.create(branch=self.branch, name='Cam')
        self.url = reverse('zone-bulk-save', args=[self.org.id, self.camera.uuid])
        self.a = Zone.objects.create(camera=self.camera, name='A', zone_type='danger', points=SQUARE)
        self.b = Zone.objects.create(camera=self.camera, name='B', zone_type='work', points=SQUARE)
        self.c = Zone.objects.create(camera=self.camera, name='C', zone_type='work', points=SQUARE)

    def zone(self, name, uuid=None, **fields):
        body = {'name': name, 'zone_type': 'work', 'points': SQUARE, **fields}
        if uuid:
            body['uuid'] = str(uuid)
        return body

    def test_create_update_delete_and_swap_names(self):
        response = self.client.post(self.url, {'zones': [
            self.zone('B', self.a.uuid, services=['ppe']),  # A and B swap names
            self.zone('A', self.b.uuid),
            self.zone('New'),
        ]})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual((response.data['created'], response.data['updated'], response.data['deleted']), (1, 2, 1))
        self.assertEqual([z['name'] for z in response.data['zones']], ['A', 'B', 'New'])
        self.a.refresh_from_db()
        self.assertEqual((self.a.name, self.a.services), ('B', ['ppe']))
        self.assertFalse(Zone.objects.filter(pk=self.c.pk).exists())

    def test_one_bad_zone_saves_nothing(self):
        response = self.client.post(self.url, {'zones': [
            self.zone('X', self.a.uuid),
            self.zone('Y', points=[[0, 0]]),
            self.zone('x'),
        ]})
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(set(response.data['errors']['zones']), {1, 2})
        self.assertEqual(Zone.objects.filter(camera=self.camera).count(), 3)
        self.a.refresh_from_db()
        self.assertEqual(self.a.name, 'A')

    def test_foreign_or_repeated_uuid_and_bad_body(self):
        other = Zone.objects.create(camera=Camera.objects.create(branch=self.branch, name='Cam 2'), name='O',
                                    zone_type='work', points=SQUARE)
        response = self.client.post(self.url, {'zones': [self.zone('X', other.uuid)]})
        self.assertIn('uuid', response.data['errors']['zones'][0])
        response = self.client.post(self.url, {'zones': [self.zone('X', self.a.uuid), self.zone('Y', self.a.uuid)]})
        self.assertIn('uuid', response.data['errors']['zones'][1])
        self.assertIn('zones', self.client.post(self.url, {}).data['errors'])

    def test_empty_list_deletes_all_and_viewer_cannot_save(self):
        self.as_user(self.viewer)
        self.assertEqual(self.client.post(self.url, {'zones': []}).status_code, 403)
        self.as_user(self.owner)
        self.assertEqual(self.client.post(self.url, {'zones': []}).data['deleted'], 3)


class ZoneOrganizationListTests(CameraTestCase):
    def test_lists_every_zone_with_its_camera_and_filters(self):
        cam1 = Camera.objects.create(branch=self.branch, section=self.section, name='Cam 1')
        cam2 = Camera.objects.create(branch=Branch.objects.create(organization=self.org, name='Site 2'), name='Cam 2')
        Zone.objects.create(camera=cam1, name='Pit', zone_type='danger', points=SQUARE, services=['ppe'])
        Zone.objects.create(camera=cam2, name='Yard', zone_type='work', points=SQUARE)
        foreign = Camera.objects.create(branch=Branch.objects.create(organization=self.other_org, name='T'), name='F')
        Zone.objects.create(camera=foreign, name='Theirs', zone_type='work', points=SQUARE)
        url = reverse('organization-zone-list', args=[self.org.id])
        data = self.client.get(url).data
        self.assertEqual(data['count'], 2)
        first = data['results'][0]
        self.assertEqual((first['camera_name'], first['branch_name'], first['section_name']),
                         ('Cam 1', 'Site', 'Tower A'))
        self.assertEqual(self.client.get(url, {'service': 'ppe'}).data['count'], 1)
        self.assertEqual(self.client.get(url, {'zone_type': 'work'}).data['count'], 1)
        self.assertEqual(self.client.get(url, {'camera': str(cam2.uuid)}).data['count'], 1)
        self.assertEqual(self.client.get(url, {'branch': str(self.branch.uuid)}).data['count'], 1)
        self.assertEqual(self.client.get(url, {'search': 'cam 2'}).data['count'], 1)
        self.assertEqual(self.client.get(reverse('organization-zone-list', args=[self.other_org.id])).status_code, 404)

    def test_bad_id_in_a_filter_is_400_not_500(self):
        for name in ['organization-zone-list', 'camera-list', 'section-list']:
            response = self.client.get(reverse(name, args=[self.org.id]), {'branch': 'bad', 'camera': 'bad'})
            self.assertEqual(response.status_code, 400, (name, response.data))
            self.assertIn('not a valid UUID', response.data['message'])


class ZoneSpecRuleTests(CameraTestCase):
    def setUp(self):
        super().setUp()
        self.camera = Camera.objects.create(branch=self.branch, name='Cam')

    def post(self, **fields):
        body = {'name': 'Z', 'zone_type': 'work', 'points': SQUARE, **fields}
        return self.client.post(self.zones_url(self.camera), body)

    def test_twisted_area_is_400(self):
        bow_tie = [[0.1, 0.1], [0.5, 0.5], [0.5, 0.1], [0.1, 0.5]]
        self.assertIn('cross', str(self.post(points=bow_tie).data['errors']['points']))
        self.assertEqual(self.post(points=[[0.1, 0.1], [0.5, 0.1], [0.3, 0.4]]).status_code, 201)

    def test_services_follow_the_zone_type_table(self):
        self.assertIn('intrusion is not for work zones', self.post(services=['intrusion']).data['message'])
        self.assertEqual(self.post(name='D', zone_type='danger', services=['intrusion', 'after_hours']).status_code,
                         201)
        self.assertIn('ppe', str(self.post(name='M', zone_type='muster', services=['ppe']).data['errors']))

    def test_midday_heat_only_outdoors(self):
        self.assertIn('is_outdoor', str(self.post(services=['midday_heat']).data['errors']))
        response = self.post(name='Out', services=['midday_heat', 'ppe'], is_outdoor=True)
        self.assertEqual(response.status_code, 201, response.data)
        zone = Zone.objects.get(uuid=response.data['uuid'])
        response = self.client.patch(self.zone_url(zone), {'is_outdoor': False})
        self.assertEqual(response.data['services'], ['ppe'])  # dropped quietly

    def test_crane_name_only_on_crane_zones(self):
        self.assertIn('crane_name', self.post(crane_name='Crane 1').data['errors'])
        self.assertEqual(self.post(name='C', zone_type='crane', crane_name='Crane 1').data['crane_name'], 'Crane 1')

    def test_stream_url_must_be_rtsp(self):
        response = self.client.post(self.cameras_url, {'name': 'G', 'branch': str(self.branch.uuid),
                                                       'stream_url': 'http://10.0.0.5/stream'})
        self.assertIn('stream_url', response.data['errors'])


class OrganizationMapTests(CameraTestCase):
    def setUp(self):
        super().setUp()
        self.map_url = reverse('organization-map', args=[self.org.id])

    def test_tree_has_every_level_with_ids(self):
        camera = Camera.objects.create(
            branch=self.branch, section=self.section, name='Cam', stream_url='rtsp://user:secret@10.0.0.5/s',
        )
        zone = Zone.objects.create(camera=camera, name='Pit', zone_type='danger', points=SQUARE)
        loose = Camera.objects.create(branch=self.branch, name='Loose')
        response = self.client.get(self.map_url)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['organization']['id'], self.org.id)
        branch = next(row for row in response.data['branches'] if row['id'] == self.branch.id)
        self.assertIsNone(branch['brand'])
        section = branch['sections'][0]
        self.assertEqual(section['id'], self.section.id)
        self.assertEqual(section['cameras'][0]['id'], camera.id)
        self.assertEqual(section['cameras'][0]['zones'][0]['id'], zone.id)
        self.assertEqual([row['id'] for row in branch['cameras_without_section']], [loose.id])
        self.assertNotIn('secret', str(response.data))

    def test_other_organization_is_404_and_its_branches_are_hidden(self):
        foreign = Branch.objects.create(organization=self.other_org, name='Foreign')
        response = self.client.get(self.map_url)
        self.assertNotIn(foreign.id, [row['id'] for row in response.data['branches']])
        self.assertEqual(self.client.get(reverse('organization-map', args=[self.other_org.id])).status_code, 404)


class CraneListTests(CameraTestCase):
    def setUp(self):
        super().setUp()
        self.cranes_url = reverse('crane-list', args=[self.org.id])
        self.other_branch = Branch.objects.create(organization=self.org, name='Site 2')

    def add_crane(self, name, branch=None, stream_status='active', camera_on=True, **fields):
        camera = Camera.objects.create(branch=branch or self.branch, name=f'{name} cam', is_active=camera_on,
                                       stream_status=stream_status, stream_url='rtsp://user:secret@10.0.0.5/s')
        return Zone.objects.create(camera=camera, name=name, zone_type='crane', points=SQUARE, **fields)

    def names(self, **params):
        return [row['name'] for row in self.client.get(self.cranes_url, params).data['cranes']]

    def test_status_problem_and_totals(self):
        self.add_crane('A', lift_on=True, lift_changed_by=self.owner, crane_name='Tower crane 1')
        self.add_crane('B')
        self.add_crane('C', lift_on=True, stream_status='disconnected')
        self.add_crane('D', camera_on=False)
        self.add_crane('E', lift_on=True, is_active=False)
        Zone.objects.create(camera=Camera.objects.create(branch=self.branch, name='X'), name='Pit',
                            zone_type='danger', points=SQUARE)
        response = self.client.get(self.cranes_url)
        self.assertEqual(response.status_code, 200, response.data)
        data = response.data
        self.assertEqual((data['total'], data['lift_on'], data['lift_off'], data['unprotected']), (5, 3, 2, 2))
        self.assertEqual([(row['name'], row['status'], row['problem']) for row in data['cranes']], [
            ('A', 'lifting', None), ('B', 'idle', None), ('C', 'unprotected', 'camera_not_working'),
            ('D', 'offline', 'camera_off'), ('E', 'unprotected', 'zone_off'),
        ])
        self.assertEqual([row['crane_name'] for row in data['cranes'][:2]], ['Tower crane 1', 'B'])
        self.assertTrue(data['cranes'][0]['lift_changed_by_name'])
        self.assertIsNone(data['cranes'][1]['lift_changed_by_name'])
        self.assertNotIn('secret', str(data))

    def test_filters(self):
        self.add_crane('A', lift_on=True)
        self.add_crane('B', branch=self.other_branch)
        self.assertEqual(self.names(lift_on='true'), ['A'])
        self.assertEqual(self.names(lift_on='false'), ['B'])
        self.assertEqual(self.names(status='idle'), ['B'])
        self.assertEqual(self.names(branch=str(self.other_branch.uuid)), ['B'])
        self.assertEqual(self.names(branch='', lift_on=''), ['A', 'B'])
        self.assertEqual(self.client.get(self.cranes_url, {'lift_on': 'true'}).data['total'], 2)

    def test_errors(self):
        for field, value in [('branch', 'junk'), ('lift_on', 'maybe'), ('status', 'flying')]:
            response = self.client.get(self.cranes_url, {field: value})
            self.assertEqual(response.status_code, 400, field)
            self.assertIn(field, response.data['errors'])
        foreign = Branch.objects.create(organization=self.other_org, name='Foreign')
        self.add_crane('Hidden', branch=foreign)
        self.assertEqual(self.names(), [])
        self.assertEqual(self.client.get(self.cranes_url, {'branch': str(foreign.uuid)}).status_code, 404)
        self.assertEqual(self.client.get(reverse('crane-list', args=[self.other_org.id])).status_code, 404)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(self.cranes_url).status_code, 401)
