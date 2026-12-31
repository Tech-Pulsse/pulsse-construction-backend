from datetime import datetime

from django.test import SimpleTestCase
from django.urls import reverse

from .models import Branch, Organization
from .serializers.schedule import is_open_at
from .test_brand_branch import BrandBranchTestCase

DAY = {'open': '07:00', 'close': '16:00'}
NIGHT = {'open': '18:00', 'close': '06:00'}


class OpenNowTests(SimpleTestCase):
    def is_open(self, moment, opening_hours, **fields):
        branch = Branch(organization=Organization(), opening_hours=opening_hours, **fields)
        return is_open_at(branch, datetime.fromisoformat(moment))

    def test_day_hours(self):
        hours = {'tuesday': DAY}
        for moment, expected in [('2026-12-29T06:59', False), ('2026-12-29T07:00', True),
                                 ('2026-12-29T15:59', True), ('2026-12-29T16:00', False),
                                 ('2026-12-30T10:00', False)]:
            self.assertEqual(self.is_open(moment, hours), expected, moment)

    def test_night_shift_ends_the_next_morning(self):
        hours = {'tuesday': NIGHT}
        for moment, expected in [('2026-12-29T03:00', False), ('2026-12-29T23:00', True),
                                 ('2026-12-30T05:59', True), ('2026-12-30T06:00', False)]:
            self.assertEqual(self.is_open(moment, hours), expected, moment)

    def test_holiday_and_special_hours(self):
        hours = {'tuesday': DAY}
        self.assertFalse(self.is_open('2026-12-29T10:00', hours, holiday_schedule={'2026-12-29': 'Day off'}))
        special = [{'name': 'Short', 'from': '2026-12-29', 'to': '2026-12-30', 'open': '09:00', 'close': '12:00'}]
        self.assertFalse(self.is_open('2026-12-29T13:00', hours, special_hours=special))
        self.assertFalse(self.is_open('2026-12-30T10:00', hours, special_hours=special))


class TimeZoneTests(BrandBranchTestCase):
    def setUp(self):
        super().setUp()
        self.url = reverse('time-zone-detect', args=[self.org.id])

    def detect(self, latitude, longitude):
        return self.client.get(self.url, {'latitude': latitude, 'longitude': longitude})

    def test_detects_the_time_zone_of_a_location(self):
        for latitude, longitude, name in [(24.7136, 46.6753, 'Asia/Riyadh'), (31.5, 74.35, 'Asia/Karachi')]:
            response = self.detect(latitude, longitude)
            self.assertEqual(response.status_code, 200, response.data)
            self.assertEqual(response.data['time_zone'], name)
        self.assertEqual(response.data['utc_offset'], '+05:00')

    def test_bad_locations_are_400(self):
        self.assertEqual(set(self.client.get(self.url).data['errors']), {'latitude', 'longitude'})
        self.assertIn('latitude', self.detect(91, 0).data['errors'])
        self.assertIn('longitude', self.detect(0, 'nan').data['errors'])
        self.assertIn('location', self.detect(0, -30).data['errors'])

    def test_any_listed_time_zone_can_be_set_on_a_branch(self):
        names = [row['time_zone'] for row in self.client.get(reverse('time-zone-list', args=[self.org.id])).data]
        self.assertIn('Asia/Karachi', names)
        branch = Branch.objects.create(organization=self.org, name='Site')
        response = self.client.patch(self.branch_url(branch), {'time_zone': 'Asia/Karachi'})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual((response.data['effective_time_zone'], response.data['utc_offset']),
                         ('Asia/Karachi', '+05:00'))
        self.assertTrue(response.data['local_time'].endswith('+05:00'))
        self.assertIsInstance(response.data['is_open_now'], bool)

    def test_other_organization_is_404_and_signed_out_is_401(self):
        self.assertEqual(self.client.get(reverse('time-zone-list', args=[self.other_org.id])).status_code, 404)
        self.client.force_authenticate(None)
        self.assertEqual(self.detect(24.7, 46.6).status_code, 401)
