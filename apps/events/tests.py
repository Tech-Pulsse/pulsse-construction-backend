import shutil
import tempfile
import uuid
from datetime import timedelta
from io import StringIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Role, User
from apps.cameras.models import Camera, Zone
from apps.edge.tests import EdgeBoxTestCase
from apps.events.models import Alert, PeopleCount, SkippedAlert
from apps.organizations.models import Branch, Organization
from apps.organizations.test_brand_branch import PASSWORD

SQUARE = [[0.1, 0.1], [0.5, 0.1], [0.5, 0.5], [0.1, 0.5]]
LINE = [[0.02, 0.93], [0.98, 0.93]]
JPEG = b'\xff\xd8\xff\xe0' + b'0' * 100
MEDIA = tempfile.mkdtemp(prefix='alert-photos-')


@override_settings(MEDIA_ROOT=MEDIA)
class EventsTestCase(EdgeBoxTestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        super().setUp()
        self.box, data = self.add_box()
        self.token = data['token']
        self.camera = Camera.objects.create(branch=self.branch, name='Gate cam')
        self.zone = Zone.objects.create(camera=self.camera, name='Pit', zone_type='danger', points=SQUARE)
        self.gate = Zone.objects.create(camera=self.camera, name='Main gate', zone_type='count_line', points=LINE,
                                        in_side='right')

    def event(self, event_type='no_ppe', **fields):
        data = fields.pop('data', {'zone_id': None, 'missing': ['hard_hat'], 'duration_s': 15.2})
        return {
            'event_id': str(uuid.uuid4()), 'event_type': event_type, 'box_id': 'ai-box-1',
            'site_id': str(self.branch.uuid), 'camera_id': str(self.camera.uuid),
            'time': '2026-12-26T10:15:30.250Z', 'data': data, 'track_id': 12, 'confidence': 0.912,
            'photo': 'x.jpg', 'status': 'new', 'shadow': False, **fields,
        }

    def count(self, gate_in=1, gate_out=0, time='2026-12-26T10:48:00Z', **fields):
        data = {'period_s': 60, 'gates': [{'gate_id': str(self.gate.uuid), 'in': gate_in, 'out': gate_out}],
                'inside': 1, 'zones': []}
        return {'event_id': str(uuid.uuid4()), 'event_type': 'people_count', 'box_id': 'ai-box-1',
                'site_id': str(self.branch.uuid), 'camera_id': str(self.camera.uuid), 'time': time, 'data': data,
                **fields}

    def send(self, events):
        self.client.force_authenticate(None)
        self.as_box(self.token)
        response = self.client.post(reverse('edge-events'), {'events': events})
        self.client.credentials()
        self.as_user(self.owner)
        return response

    def upload(self, event_id, content=JPEG, name='p.jpg'):
        self.client.force_authenticate(None)
        self.as_box(self.token)
        response = self.client.post(reverse('edge-alert-photo', args=[event_id]),
                                    {'photo': SimpleUploadedFile(name, content, 'image/jpeg')}, format='multipart')
        self.client.credentials()
        self.as_user(self.owner)
        return response


class EdgeEventsTests(EventsTestCase):
    def test_batch_is_saved_with_severity_detail_and_numbers(self):
        fire = self.event('fire_smoke', data={'kind': 'smoke'}, track_id=None)
        response = self.send([self.event(), fire, self.count(1, 0)])
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data, {'accepted': 3, 'duplicates': 0, 'rejected': []})
        ppe, smoke = Alert.objects.order_by('number')
        self.assertEqual((ppe.number, ppe.severity, ppe.detail, ppe.status), (1001, 'medium', 'No hard hat', 'open'))
        self.assertEqual((smoke.number, smoke.severity, smoke.detail), (1002, 'critical', 'Smoke'))
        self.assertEqual(ppe.occurred_at.isoformat(), '2026-12-26T10:15:30.250000+00:00')
        self.assertEqual((ppe.camera_name, ppe.edge_box, ppe.organization), ('Gate cam', self.box, self.org))
        row = PeopleCount.objects.get()
        self.assertEqual((row.gate, row.in_count, row.out_count, row.gate_name), (self.gate, 1, 0, 'Main gate'))
        self.assertEqual(row.period_end - row.period_start, timedelta(seconds=60))

    def test_sending_again_saves_once(self):
        events = [self.event(), self.count()]
        self.send(events)
        response = self.send(events + [events[0]])
        self.assertEqual(response.data, {'accepted': 0, 'duplicates': 3, 'rejected': []})
        self.assertEqual((Alert.objects.count(), PeopleCount.objects.count()), (1, 1))

    def test_bad_events_are_rejected_one_by_one(self):
        other_site = Branch.objects.create(organization=self.org, name='Site 2')
        foreign_camera = Camera.objects.create(branch=other_site, name='Elsewhere')
        foreign_zone = Zone.objects.create(camera=foreign_camera, name='Z', zone_type='danger', points=SQUARE)
        bad = [
            self.event(event_type='flying'),
            self.event(site_id=str(other_site.uuid)),
            self.event(camera_id=str(foreign_camera.uuid)),
            self.event(camera_id='cam-dev-01'),
            self.event(time='yesterday'),
            self.event(time='2026-12-26T10:15:30'),  # no time zone
            self.event(time='2026-02-30T10:15:30Z'),
            self.event(time='2026-13-01T10:15:30Z'),
            self.event(confidence=1.5),
            self.event(data={'zone_id': str(foreign_zone.uuid)}),
            self.count(data={'period_s': 60, 'gates': [{'gate_id': 'gate-1', 'in': 1, 'out': 0}]}),
            self.count(data={'period_s': 60, 'gates': [{'gate_id': str(self.zone.uuid), 'in': 1, 'out': 0}]}),
            self.count(data={'period_s': 60, 'gates': [{'gate_id': str(self.gate.uuid), 'in': -1, 'out': 0}]}),
            self.event(event_id='not-a-uuid'),
        ]
        response = self.send(bad + [self.event()])
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['accepted'], 1)
        self.assertEqual(len(response.data['rejected']), len(bad))
        self.assertIn('not a camera of this site', response.data['rejected'][3]['error'])
        self.assertEqual(Alert.objects.count(), 1)

    def test_private_fields_are_dropped(self):
        event = self.event(gender='male', data={'missing': ['vest'], 'face_id': 'abc', 'employee_id': 7})
        self.send([event])
        alert = Alert.objects.get()
        self.assertEqual(alert.data, {'missing': ['vest']})
        self.assertEqual(alert.detail, 'No vest')

    def test_shadow_from_the_box_or_the_site(self):
        self.send([self.event(shadow=True)])
        Branch.objects.filter(pk=self.branch.pk).update(shadow_until=timezone.now() + timedelta(days=1))
        self.send([self.event(shadow=False, track_id=13)])
        self.assertEqual(list(Alert.objects.values_list('shadow', flat=True)), [True, True])

    def test_pilot_alerts_are_setup_until_shadow_mode_starts(self):
        now = timezone.now()
        for number, (pilot, shadow, expected) in enumerate([
            ((1, 98), None, (False, False)),
            ((-1, 97), None, (True, False)),
            ((-1, 97), (27, 55), (True, False)),
            ((-36, 62), (-8, 20), (False, True)),
            ((-60, 38), (-32, -4), (False, False)),
            ((-1, 97), (-32, -4), (True, False)),
            ((-99, -1), None, (False, False)),
        ]):
            dates = [now + timedelta(days=days) for days in pilot]
            dates += [now + timedelta(days=days) for days in shadow] if shadow else [None, None]
            Branch.objects.filter(pk=self.branch.pk).update(
                pilot_from=dates[0], pilot_until=dates[1], shadow_from=dates[2], shadow_until=dates[3])
            event = self.event(track_id=100 + number)
            self.send([event])
            alert = Alert.objects.get(uuid=event['event_id'])
            self.assertEqual((alert.setup, alert.shadow), expected, (pilot, shadow))

    def test_bad_batches_and_auth(self):
        self.assertEqual(self.send([]).status_code, 400)
        self.assertEqual(self.send([self.event()] * 201).status_code, 400)
        self.as_user(self.owner)
        self.assertEqual(self.client.post(reverse('edge-events'), {'events': [self.event()]}).status_code, 403)
        self.client.force_authenticate(None)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer box_wrong')
        self.assertEqual(self.client.post(reverse('edge-events'), {'events': [self.event()]}).status_code, 401)


class RepeatedAlertTests(EventsTestCase):
    def at(self, time, **fields):
        return self.event(time=f'2026-12-26T{time}Z', **fields)

    def test_same_alert_within_five_minutes_is_skipped(self):
        first, repeat, later = self.at('10:00:00'), self.at('10:04:59'), self.at('10:05:00')
        self.assertEqual(self.send([first]).data, {'accepted': 1, 'duplicates': 0, 'rejected': []})
        self.assertEqual(self.send([repeat, later]).data, {'accepted': 1, 'duplicates': 1, 'rejected': []})
        self.assertEqual(self.send([repeat]).data, {'accepted': 0, 'duplicates': 1, 'rejected': []})
        self.assertEqual({str(value) for value in Alert.objects.values_list('uuid', flat=True)},
                         {first['event_id'], later['event_id']})
        self.assertEqual(list(Alert.objects.order_by('number').values_list('number', flat=True)), [1001, 1002])

    def test_different_alerts_are_kept(self):
        self.send([self.at('10:00:00'), self.at('10:00:10', track_id=13), self.at('10:00:20', shadow=True),
                   self.at('10:00:30', data={'missing': ['vest']}),
                   self.at('10:00:40', data={'zone_id': str(self.zone.uuid), 'missing': ['hard_hat']})])
        self.assertEqual((Alert.objects.count(), SkippedAlert.objects.count()), (5, 0))

    def test_photo_of_a_skipped_alert_is_accepted_and_not_saved(self):
        first, repeat = self.at('10:00:00'), self.at('10:01:00')
        self.send([first, repeat])
        self.assertEqual(self.upload(repeat['event_id']).status_code, 200)
        self.assertFalse(Alert.objects.get().photo)

    def test_command_deletes_open_repeats_with_their_photos(self):
        events = [self.at('10:00:00'), self.at('10:10:00'), self.at('10:20:00')]
        self.send(events)
        for event in events:
            self.upload(event['event_id'])
        start = Alert.objects.get(uuid=events[0]['event_id']).occurred_at
        for minute, event in enumerate(events):
            Alert.objects.filter(uuid=event['event_id']).update(occurred_at=start + timedelta(minutes=minute))
        Alert.objects.filter(uuid=events[2]['event_id']).update(status='resolved')
        photo = Alert.objects.get(uuid=events[1]['event_id']).photo
        call_command('remove_repeated_alerts', stdout=StringIO())
        self.assertEqual(Alert.objects.count(), 3)
        with self.captureOnCommitCallbacks(execute=True):
            call_command('remove_repeated_alerts', '--apply', stdout=StringIO())
        self.assertEqual({str(value) for value in Alert.objects.values_list('uuid', flat=True)},
                         {events[0]['event_id'], events[2]['event_id']})
        self.assertFalse(photo.storage.exists(photo.name))


class EdgePhotoTests(EventsTestCase):
    def test_photo_saved_replaced_and_checked(self):
        event = self.event()
        self.assertEqual(self.upload(event['event_id']).status_code, 404)  # before its event
        self.send([event])
        self.assertEqual(self.upload(event['event_id']).status_code, 200)
        alert = Alert.objects.get()
        self.assertTrue(alert.photo.name.endswith(f'{self.branch.uuid}/2026/12/{alert.uuid}.jpg'))
        self.assertEqual(self.upload(event['event_id'], JPEG + b'1').status_code, 200)
        alert.refresh_from_db()
        self.assertTrue(alert.photo.name.endswith(f'{alert.uuid}.jpg'))  # same name, replaced
        self.assertEqual(self.upload(event['event_id'], b'PNG....').status_code, 400)
        big = JPEG + b'0' * (2 * 1024 * 1024)
        self.assertEqual(self.upload(event['event_id'], big).status_code, 413)

    def test_another_sites_alert_is_404(self):
        event = self.event()
        self.send([event])
        Alert.objects.update(branch=Branch.objects.create(organization=self.org, name='Site 2'))
        self.assertEqual(self.upload(event['event_id']).status_code, 404)


class AlertApiTests(EventsTestCase):
    def setUp(self):
        super().setUp()
        self.events = [self.event(), self.event('fire_smoke', data={'kind': 'fire'}, track_id=None),
                       self.event(shadow=True)]
        self.send(self.events)
        self.list_url = reverse('alert-list', args=[self.org.id])

    def test_list_hides_shadow_and_filters(self):
        data = self.client.get(self.list_url).data
        self.assertEqual(data['count'], 2)
        row = next(r for r in data['results'] if r['type'] == 'no_ppe')
        self.assertEqual((row['camera_name'], row['branch_name'], row['detail']), ('Gate cam', 'Site', 'No hard hat'))
        self.assertIsNone(row['photo_url'])
        self.assertEqual(self.client.get(self.list_url, {'shadow': 'all'}).data['count'], 2)
        self.assertEqual(self.client.get(self.list_url, {'severity': 'critical'}).data['count'], 1)
        self.assertEqual(self.client.get(self.list_url, {'search': 'ALR-1001'}).data['count'], 1)
        self.assertEqual(self.client.get(self.list_url, {'camera': str(self.camera.uuid)}).data['count'], 2)
        self.assertEqual(self.client.get(self.list_url, {'from': '2026-12-27'}).data['count'], 0)
        self.assertEqual(self.client.get(self.list_url, {'type': 'bad'}).status_code, 400)
        since = (timezone.now() + timedelta(seconds=1)).isoformat()
        self.assertEqual(self.client.get(self.list_url, {'since': since}).data['count'], 0)

    def test_impossible_dates_are_400(self):
        for value in ('2026-02-30', '2026-02-30T10:15:00Z'):
            response = self.client.get(self.list_url, {'from': value})
            self.assertEqual(response.status_code, 400)
            self.assertIn('from', response.data['errors'])

    def test_summary(self):
        response = self.client.get(reverse('alert-summary', args=[self.org.id]))
        self.assertEqual(response.data, {'open': 2, 'critical_open': 1, 'resolved': 0, 'false_alarm': 0,
                                         'reviewed': 0, 'waiting_decision': 0, 'unread': 2,
                                         'by_type': {'no_ppe': 1, 'fire_smoke': 1}})

    def test_rule_and_label(self):
        rows = {row['type']: row for row in self.client.get(self.list_url).data['results']}
        self.assertEqual((rows['fire_smoke']['rule'], rows['fire_smoke']['type_label']), ('R7', 'Fire or smoke'))
        self.assertEqual((rows['fire_smoke']['severity'], rows['fire_smoke']['detail']), ('critical', 'Fire'))
        self.assertEqual(rows['no_ppe']['rule'], 'R1')

    def test_read_per_user(self):
        summary_url = reverse('alert-summary', args=[self.org.id])
        first = self.events[0]['event_id']
        self.assertEqual({row['is_read'] for row in self.client.get(self.list_url).data['results']}, {False})
        self.assertTrue(self.client.get(reverse('alert-detail', args=[self.org.id, first])).data['is_read'])
        self.assertEqual(self.client.get(summary_url).data['unread'], 1)
        unread = self.client.get(self.list_url, {'read': 'false'}).data['results']
        self.assertEqual([row['uuid'] for row in unread], [self.events[1]['event_id']])
        self.assertEqual(self.client.get(self.list_url, {'read': 'maybe'}).status_code, 400)
        self.as_user(self.viewer)  # someone else still sees it as new
        self.assertEqual(self.client.get(summary_url).data['unread'], 2)
        mark = reverse('alert-mark-read', args=[self.org.id])
        self.assertEqual(self.client.post(mark, {'all': True}, format='json').data['marked'], 2)
        self.assertEqual(self.client.get(summary_url).data['unread'], 0)
        response = self.client.post(reverse('alert-mark-unread', args=[self.org.id, first]))
        self.assertFalse(response.data['is_read'])
        self.assertEqual(self.client.post(mark, {'uuids': [first]}, format='json').data['marked'], 1)
        self.assertEqual(self.client.post(mark, {}, format='json').status_code, 400)

    def test_resolve_once(self):
        url = reverse('alert-resolve', args=[self.org.id, self.events[1]['event_id']])
        response = self.client.post(url, {'status': 'false_alarm', 'note': 'Welding sparks, not fire.'})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual((response.data['status'], response.data['resolved_by']), ('false_alarm', self.owner.id))
        self.assertEqual(response.data['resolved_by_role'], self.owner.role.name)
        self.assertEqual(self.client.post(url, {'status': 'resolved'}).status_code, 409)
        self.as_user(self.viewer)
        other = reverse('alert-resolve', args=[self.org.id, self.events[0]['event_id']])
        self.assertEqual(self.client.post(other, {'status': 'resolved'}).status_code, 403)

    def test_reviewed_list_and_total(self):
        self.client.post(reverse('alert-resolve', args=[self.org.id, self.events[1]['event_id']]),
                         {'status': 'false_alarm'})
        for status, event in [('reviewed', self.events[1]), ('open', self.events[0])]:
            rows = self.client.get(self.list_url, {'status': status}).data['results']
            self.assertEqual([row['uuid'] for row in rows], [event['event_id']])
        summary = self.client.get(reverse('alert-summary', args=[self.org.id])).data
        self.assertEqual((summary['open'], summary['reviewed']), (1, 1))

    def role_user(self, key):
        return User.objects.create_user(
            email=f'{key}@acme.com', password=PASSWORD, organization=self.org, role=Role.objects.get(key=key))

    def test_who_sees_setup_and_shadow_alerts(self):
        setup, live, shadow = (event['event_id'] for event in self.events)
        Alert.objects.filter(uuid=setup).update(setup=True)
        self.upload(setup)
        root = User.objects.create_superuser(email='root@acme.com', password=PASSWORD)
        site_team = [self.role_user(key) for key in ('manager', 'supervisor', 'safety_officer')]
        for users, visible in [
            ([root], {setup, live, shadow}),
            (site_team, {live, shadow}),
            ([self.owner, self.role_user('admin'), self.viewer], {live}),
        ]:
            for user in users:
                self.as_user(user)
                rows = self.client.get(self.list_url, {'shadow': 'all'}).data['results']
                self.assertEqual({row['uuid'] for row in rows}, visible, user)
                summary = self.client.get(reverse('alert-summary', args=[self.org.id])).data
                self.assertEqual(summary['open'], len(visible - {shadow}), user)
                for uuid_ in (setup, live, shadow):
                    detail = self.client.get(reverse('alert-detail', args=[self.org.id, uuid_]))
                    self.assertEqual(detail.status_code, 200 if uuid_ in visible else 404, user)
                photo = self.client.get(reverse('alert-photo', args=[self.org.id, setup]))
                self.assertEqual(photo.status_code, 200 if setup in visible else 404, user)
        self.as_user(self.owner)
        response = self.client.post(reverse('alert-resolve', args=[self.org.id, shadow]), {'status': 'resolved'})
        self.assertEqual(response.status_code, 404)
        self.as_user(root)
        self.assertEqual(self.client.get(self.list_url, {'setup': 'true'}).data['count'], 1)
        self.assertEqual(self.client.get(self.list_url, {'setup': 'bad'}).status_code, 400)

    def test_supervisor_marks_then_safety_officer_decides(self):
        supervisor, officer = self.role_user('supervisor'), self.role_user('safety_officer')
        event = self.events[1]['event_id']
        resolve = reverse('alert-resolve', args=[self.org.id, event])
        decide = reverse('alert-decide', args=[self.org.id, event])
        self.as_user(officer)
        self.assertEqual(self.client.post(decide, {'decision': 'no_issue'}).status_code, 409)
        self.as_user(supervisor)
        self.assertEqual(self.client.post(resolve, {'status': 'false_alarm', 'note': 'Flag'}).status_code, 200)
        self.assertEqual(self.client.post(decide, {'decision': 'no_issue'}).status_code, 403)
        waiting = {'decision': 'waiting'}
        self.assertEqual(self.client.get(self.list_url, waiting).data['count'], 1)
        self.as_user(officer)
        self.assertIn('decision', self.client.post(decide, {'decision': 'maybe'}).data['errors'])
        for decision in ('problem', 'no_issue'):
            data = self.client.post(decide, {'decision': decision, 'note': 'Checked'}).data
            self.assertEqual((data['decision'], data['decided_by'], data['decided_by_role']),
                             (decision, officer.id, 'Safety officer'))
        self.assertEqual((data['status'], data['note'], data['resolved_by']), ('false_alarm', 'Flag', supervisor.id))
        self.assertEqual(self.client.get(self.list_url, waiting).data['count'], 0)
        self.assertEqual(self.client.get(self.list_url, {'decision': 'no_issue'}).data['count'], 1)
        self.assertEqual(self.client.get(self.list_url, {'decision': 'bad'}).status_code, 400)

    def test_owner_and_admin_cannot_decide(self):
        url = reverse('alert-decide', args=[self.org.id, self.events[0]['event_id']])
        for user in (self.owner, self.role_user('admin'), self.viewer):
            self.as_user(user)
            self.assertEqual(self.client.post(url, {'decision': 'no_issue'}).status_code, 403)

    def test_detail_photo_and_signed_link(self):
        event_id = self.events[0]['event_id']
        self.upload(event_id)
        detail = self.client.get(reverse('alert-detail', args=[self.org.id, event_id])).data
        self.assertEqual((detail['track_id'], detail['box_name']), (12, 'Box 1'))
        link = detail['photo_url']
        self.client.force_authenticate(None)  # an <img> sends no login
        response = self.client.get(link)
        self.assertEqual((response.status_code, response['Content-Type']), (200, 'image/jpeg'))
        self.assertEqual(b''.join(response.streaming_content), JPEG)
        other_alert = self.events[1]['event_id']
        token = link.split('token=')[1]
        url = reverse('alert-photo', args=[self.org.id, other_alert])
        self.assertEqual(self.client.get(url, {'token': token}).status_code, 403)  # one alert only
        self.assertEqual(self.client.get(reverse('alert-photo', args=[self.org.id, event_id])).status_code, 401)

    def test_other_organization_cannot_see(self):
        self.assertEqual(self.client.get(reverse('alert-list', args=[self.other_org.id])).status_code, 404)
        url = reverse('alert-detail', args=[self.other_org.id, self.events[0]['event_id']])
        self.assertEqual(self.client.get(url).status_code, 404)


class PeopleCountApiTests(EventsTestCase):
    def setUp(self):
        super().setUp()
        # Riyadh is UTC+3: 22:30 UTC on the 9th is 01:30 on the 10th there.
        self.send([
            self.count(2, 0, '2025-03-10T05:01:00Z'),
            self.count(3, 1, '2025-03-10T05:59:00Z'),
            self.count(1, 4, '2025-03-09T22:30:00Z'),
            self.count(9, 9, '2025-03-09T20:59:00Z'),  # 23:59 on the 9th in Riyadh
        ])
        self.params = {'branch': str(self.branch.uuid), 'date': '2025-03-10'}

    def url(self, name):
        return reverse(f'people-count-{name}', args=[self.org.id])

    def test_gates_and_summary_use_the_branch_day(self):
        gates = self.client.get(self.url('gates'), self.params).data
        self.assertEqual(set(gates), {'updated_at', 'summary', 'gates'})
        self.assertEqual(gates['gates'], [{
            'gate_uuid': self.gate.uuid, 'gate': 'Main gate', 'camera': 'Gate cam',
            'in': 6, 'out': 5, 'in_minus_out': 1, 'branch_uuid': self.branch.uuid,
            'location': 'Site', 'date': self.parse('2025-03-10'),
        }])
        summary = self.client.get(self.url('summary'), self.params).data
        self.assertEqual((summary['in'], summary['out'], summary['inside_now'], summary['stale']), (6, 5, 1, False))

    def test_all_branches_when_branch_left_out(self):
        other = Branch.objects.create(organization=self.org, name='Another site')
        camera = Camera.objects.create(branch=other, name='Yard cam')
        Zone.objects.create(camera=camera, name='Yard gate', zone_type='count_line', points=LINE, in_side='right')
        gates = self.client.get(self.url('gates'), {'date': '2025-03-10'}).data['gates']
        self.assertEqual([(g['location'], g['gate'], g['in'], g['out']) for g in gates],
                         [('Another site', 'Yard gate', 0, 0), ('Site', 'Main gate', 6, 5)])
        summary = self.client.get(self.url('summary'), {'date': '2025-03-10'}).data
        self.assertEqual((summary['in'], summary['out'], summary['inside_now']), (6, 5, 1))

    def test_gates_include_the_same_summary(self):
        for params in (self.params, {'date': '2025-03-10'}, {'branch': str(self.branch.uuid)}, {}):
            gates = self.client.get(self.url('gates'), params).data
            summary = self.client.get(self.url('summary'), params).data
            self.assertEqual({**gates['summary'], 'updated_at': gates['updated_at']}, summary)
            self.assertEqual(gates['summary']['in'], sum(gate['in'] for gate in gates['gates']))
            self.assertEqual(gates['summary']['out'], sum(gate['out'] for gate in gates['gates']))

    def test_query_count_does_not_grow_with_branches(self):
        def queries(name):
            with CaptureQueriesContext(connection) as captured:
                self.assertEqual(self.client.get(self.url(name)).status_code, 200)
            return len(captured)

        before = {name: queries(name) for name in ('gates', 'summary')}
        for number in range(5):
            branch = Branch.objects.create(organization=self.org, name=f'Extra {number}', time_zone='Asia/Riyadh')
            camera = Camera.objects.create(branch=branch, name='Cam')
            Zone.objects.create(camera=camera, name='Gate', zone_type='count_line', points=LINE, in_side='right')
        self.assertEqual({name: queries(name) for name in ('gates', 'summary')}, before)

    def test_impossible_date_is_400(self):
        url = reverse('people-count-gates', args=[self.org.id])
        response = self.client.get(url, {'date': '2026-02-30'})
        self.assertEqual(response.status_code, 400)
        self.assertIn('date', response.data['errors'])

    def test_organization_without_branches_is_empty(self):
        self.as_user(User.objects.create_superuser(email='root@pulsse.com', password=PASSWORD))
        empty = Organization.objects.create(name='Empty')
        gates = self.client.get(reverse('people-count-gates', args=[empty.id])).data
        self.assertEqual(gates['gates'], [])
        self.assertEqual(gates['summary'], {'in': 0, 'out': 0, 'inside_now': 0, 'stale': False})

    def test_inside_never_below_zero_and_stale_today(self):
        now = timezone.now().replace(microsecond=0)
        self.send([self.count(0, 3, (now - timedelta(minutes=10)).isoformat())])
        summary = self.client.get(self.url('summary'), {'branch': str(self.branch.uuid)}).data
        self.assertEqual(summary['inside_now'], 0)
        self.assertTrue(summary['stale'])

    def test_timeline_and_daily(self):
        timeline = self.client.get(self.url('timeline'), self.params).data
        self.assertEqual(len(timeline['rows']), 24)
        self.assertEqual(timeline['rows'][0]['start'], '2025-03-09T21:00:00Z')  # midnight in Riyadh
        self.assertEqual((timeline['rows'][1]['in'], timeline['rows'][8]['in']), (1, 5))
        quarter = self.client.get(self.url('timeline'), {**self.params, 'bucket': '15m'}).data
        self.assertEqual(len(quarter['rows']), 96)
        daily = self.client.get(self.url('daily'), {'branch': str(self.branch.uuid), 'from': '2025-03-09',
                                                    'to': '2025-03-10'}).data
        self.assertEqual(daily['rows'], [{'date': self.parse('2025-03-09'), 'in': 9, 'out': 9},
                                         {'date': self.parse('2025-03-10'), 'in': 6, 'out': 5}])
        response = self.client.get(self.url('daily'), {'branch': str(self.branch.uuid), 'from': '2024-01-01',
                                                       'to': '2025-03-10'})
        self.assertEqual(response.status_code, 400)

    @staticmethod
    def parse(value):
        from datetime import date
        return date.fromisoformat(value)

    def test_permission_and_branch_required(self):
        self.assertEqual(self.client.get(self.url('timeline')).status_code, 400)
        role = Role.objects.create(key='none', name='No access')
        self.as_user(User.objects.create_user(email='n@acme.com', password=PASSWORD, organization=self.org,
                                              role=role))
        self.assertEqual(self.client.get(self.url('summary'), self.params).status_code, 403)
