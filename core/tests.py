from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User


class ApiDocsTests(TestCase):
    def test_docs_are_staff_only(self):
        self.assertIn(self.client.get(reverse('api-schema')).status_code, (401, 403))
        User.objects.create_user(email='worker@site.com', password='x')
        self.client.login(email='worker@site.com', password='x')
        self.assertIn(self.client.get(reverse('api-schema')).status_code, (401, 403))

    def test_staff_gets_the_schema_with_every_endpoint(self):
        User.objects.create_superuser(email='root@site.com', password='x')
        self.client.login(email='root@site.com', password='x')
        response = self.client.get(reverse('api-schema'), HTTP_ACCEPT='application/vnd.oai.openapi+json')
        self.assertEqual(response.status_code, 200)
        paths = response.json()['paths']
        for path in ('/api/auth/login/', '/api/auth/me/', '/api/roles/'):
            self.assertIn(path, paths)
        self.assertEqual(self.client.get(reverse('api-docs')).status_code, 200)


class JsonOnlyTests(TestCase):
    def test_form_data_is_refused(self):
        response = self.client.post(reverse('auth-login'), {'email': 'a@b.com', 'password': 'x'})  # multipart
        self.assertEqual(response.status_code, 415)
        self.assertEqual(response.json()['code'], 'unsupported_media_type')
