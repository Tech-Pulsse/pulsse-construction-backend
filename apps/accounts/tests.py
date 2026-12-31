from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.conf import settings
from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.urls import reverse
from rest_framework.fields import DateTimeField
from rest_framework.test import APITestCase
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from apps.organizations.models import Organization
from core.permissions import HasPermission

from .models import FULL_ACCESS, PasswordResetToken, Permission, Role, User

PASSWORD = 'Strong-pass-123'


class AuthTestCase(APITestCase):
    def setUp(self):
        cache.clear()  # throttle counts live in the cache
        call_command('seed_roles', stdout=StringIO())
        self.roles = {role.key: role for role in Role.objects.all()}
        self.org = Organization.objects.create(name='Acme Builders')
        self.user = User.objects.create_user(
            email='Worker@Site.com', password=PASSWORD, first_name='Ali', last_name='Khan',
            organization=self.org, role=self.roles['admin'],
        )

    def post(self, name, body, **extra):
        return self.client.post(reverse(name), body, format='json', **extra)

    def login(self, email='worker@site.com', password=PASSWORD, **extra):
        return self.post('auth-login', {'email': email, 'password': password, **extra})

    @property
    def refresh_cookie(self):
        return self.client.cookies[settings.REFRESH_COOKIE_NAME]

    def login_token(self, **extra):
        self.login(**extra)
        return self.refresh_cookie.value

    def refresh(self, token=None, **extra):
        if token is not None:
            self.client.cookies[settings.REFRESH_COOKIE_NAME] = token
        return self.post('auth-token-refresh', {}, **extra)

    def me(self, access=None):
        if access:
            self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')
        return self.client.get(reverse('auth-me'))

    def refresh_lifetime(self, token):
        payload = RefreshToken(token).payload
        return timedelta(seconds=payload['exp'] - payload['iat'])

    def assertError(self, response, status, code):
        """Every error has a readable message (as `message` and `detail`) and a code."""
        self.assertEqual(response.status_code, status, response.data)
        self.assertEqual(response.data['code'], code)
        self.assertTrue(response.data['message'])
        self.assertEqual(response.data['message'], response.data['detail'])


class LoginTests(AuthTestCase):
    def test_returns_tokens_and_user_in_the_agreed_shape(self):
        response = self.login()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['access'])
        self.assertNotIn('refresh', response.data)
        self.assertEqual(response.data['user'], {
            'id': self.user.id,
            'email': 'worker@site.com',
            'name': 'Ali Khan',
            'role': 'admin',
            'roleLabel': 'Admin',
            'roleDescription': self.roles['admin'].description,
            'date_joined': DateTimeField().to_representation(self.user.date_joined),
            'organization': {'id': self.org.id, 'name': 'Acme Builders'},
            'permissions': sorted(self.roles['admin'].permissions.values_list('code', flat=True)),
        })

    def test_email_is_case_insensitive(self):
        self.assertEqual(self.login(email='  WORKER@site.COM ').status_code, 200)

    def test_name_falls_back_to_email_and_missing_role_or_org_is_null(self):
        User.objects.create_user(email='bare@site.com', password=PASSWORD)
        user = self.login(email='bare@site.com').data['user']
        self.assertEqual(user['name'], 'bare@site.com')
        self.assertIsNone(user['role'])
        self.assertIsNone(user['roleLabel'])
        self.assertEqual(user['roleDescription'], '')
        self.assertIsNone(user['organization'])
        self.assertEqual(user['permissions'], [])

    def test_superuser_without_role(self):
        User.objects.create_superuser(email='root@site.com', password=PASSWORD)
        user = self.login(email='root@site.com').data['user']
        self.assertEqual((user['role'], user['roleLabel']), ('superuser', 'Super admin'))
        self.assertEqual(len(user['permissions']), Permission.objects.count())

    # --- errors --------------------------------------------------------------

    def test_wrong_password_is_401(self):
        self.assertError(self.login(password='nope'), 401, 'invalid_credentials')

    def test_unknown_email_looks_exactly_like_a_wrong_password(self):
        self.assertEqual(self.login(email='nobody@site.com').data, self.login(password='nope').data)

    def test_inactive_account_is_403(self):
        self.user.is_active = False
        self.user.save()
        response = self.login()
        self.assertError(response, 403, 'account_inactive')
        self.assertIn('not active', response.data['message'])

    def test_inactive_account_with_wrong_password_is_still_401(self):
        # 403 is only given to someone who knows the password, so it reveals nothing.
        self.user.is_active = False
        self.user.save()
        self.assertError(self.login(password='nope'), 401, 'invalid_credentials')

    def test_inactive_organization_is_403(self):
        self.org.is_active = False
        self.org.save()
        self.assertError(self.login(), 403, 'organization_inactive')

    def test_too_many_tries_is_429(self):
        # DRF reads the rates once at import, so patch the class rather than settings.
        with patch.object(ScopedRateThrottle, 'THROTTLE_RATES', {'login': '3/min'}):
            codes = [self.login(password='nope').status_code for _ in range(3)]
            response = self.login(password='nope')
        self.assertEqual(codes, [401, 401, 401])
        self.assertError(response, 429, 'throttled')
        self.assertIn('Too many attempts', response.data['message'])
        self.assertGreater(response.data['retry_after'], 0)

    def test_missing_field_is_400_with_a_readable_message(self):
        response = self.post('auth-login', {'password': PASSWORD})
        self.assertError(response, 400, 'invalid')
        self.assertEqual(response.data['message'], 'Email: This field is required.')
        self.assertIn('email', response.data['errors'])

    def test_bad_email_format_is_400(self):
        response = self.login(email='not-an-email')
        self.assertError(response, 400, 'invalid')
        self.assertEqual(response.data['message'], 'Email: Enter a valid email address.')

    def test_broken_json_is_400(self):
        response = self.client.post(reverse('auth-login'), '{bad json', content_type='application/json')
        self.assertError(response, 400, 'parse_error')


class RememberTests(AuthTestCase):
    def test_remember_gives_a_longer_refresh_token(self):
        self.assertFalse(self.login().data['remember'])
        self.assertEqual(self.refresh_lifetime(self.refresh_cookie.value), api_settings.REFRESH_TOKEN_LIFETIME)
        self.assertEqual(self.refresh_cookie['max-age'], '')
        self.assertTrue(self.login(remember=True).data['remember'])
        self.assertEqual(self.refresh_lifetime(self.refresh_cookie.value), settings.REMEMBER_ME_REFRESH_LIFETIME)
        self.assertEqual(self.refresh_cookie['max-age'], settings.REMEMBER_ME_REFRESH_LIFETIME.total_seconds())

    def test_remember_survives_a_refresh(self):
        self.login(remember=True)
        self.assertTrue(self.refresh().data['remember'])
        self.assertEqual(self.refresh_lifetime(self.refresh_cookie.value), settings.REMEMBER_ME_REFRESH_LIFETIME)


class TokenRefreshTests(AuthTestCase):
    def test_returns_a_new_access_token_and_cookie(self):
        old = self.login_token()
        response = self.refresh()
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('refresh', response.data)
        self.assertNotEqual(self.refresh_cookie.value, old)
        self.assertEqual(str(AccessToken(response.data['access'])['user_id']), str(self.user.id))

    def test_a_refresh_token_works_only_once(self):
        token = self.login_token()
        self.assertEqual(self.refresh(token).status_code, 200)
        self.assertError(self.refresh(token), 401, 'session_expired')

    def test_access_token_is_not_a_refresh_token(self):
        self.assertError(self.refresh(self.login().data['access']), 401, 'session_expired')

    def test_garbage_is_401(self):
        self.assertError(self.refresh('not-a-token'), 401, 'session_expired')

    def test_missing_cookie_is_401(self):
        self.assertError(self.refresh(), 401, 'session_expired')

    def test_a_token_in_the_body_is_ignored(self):
        token = self.login_token()
        self.client.cookies.clear()
        self.assertError(self.post('auth-token-refresh', {'refresh': token}), 401, 'session_expired')

    def test_cookie_cannot_be_read_by_scripts_or_sent_from_other_sites(self):
        self.login()
        self.assertTrue(self.refresh_cookie['httponly'])
        self.assertEqual(self.refresh_cookie['samesite'], settings.REFRESH_COOKIE_SAMESITE)
        self.assertEqual(self.refresh_cookie['path'], settings.REFRESH_COOKIE_PATH)

    def test_other_origins_are_refused(self):
        self.login()
        for name in ('auth-token-refresh', 'auth-logout'):
            for origin in ('https://evil.example', 'null'):
                self.assertError(self.post(name, {}, HTTP_ORIGIN=origin), 403, 'permission_denied')
        self.assertEqual(self.refresh(HTTP_ORIGIN=settings.CORS_ALLOWED_ORIGINS[0]).status_code, 200)

    def test_a_refused_refresh_keeps_the_cookie(self):
        response = self.refresh('not-a-token')
        self.assertNotIn(settings.REFRESH_COOKIE_NAME, response.cookies)

    def test_password_change_ends_old_sessions(self):
        tokens = self.login().data
        self.user.set_password('Another-pass-456')
        self.user.save()
        self.assertError(self.refresh(), 401, 'session_expired')
        self.assertError(self.me(tokens['access']), 401, 'token_not_valid')

    def test_deactivated_user_cannot_refresh(self):
        token = self.login_token()
        self.user.is_active = False
        self.user.save()
        self.assertError(self.refresh(token), 401, 'session_expired')

    def test_deactivated_organization_cannot_refresh(self):
        token = self.login_token()
        self.org.is_active = False
        self.org.save()
        self.assertError(self.refresh(token), 401, 'session_expired')


class LogoutTests(AuthTestCase):
    def test_logout_blacklists_the_refresh_token(self):
        token = self.login_token()
        response = self.post('auth-logout', {})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['message'], 'Logged out.')
        self.assertEqual(self.refresh_cookie.value, '')
        self.assertError(self.refresh(token), 401, 'session_expired')

    def test_logout_twice_with_garbage_or_no_cookie_is_still_200(self):
        token = self.login_token()
        for value in (token, token, 'garbage', ''):
            self.client.cookies[settings.REFRESH_COOKIE_NAME] = value
            self.assertEqual(self.post('auth-logout', {}).status_code, 200)


class MeTests(AuthTestCase):
    def test_returns_the_user(self):
        tokens = self.login().data
        response = self.me(tokens['access'])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, tokens['user'])

    def test_no_token_is_401(self):
        response = self.me()
        self.assertError(response, 401, 'not_authenticated')
        self.assertEqual(response.data['message'], 'Please sign in to continue.')

    def test_bad_token_is_401(self):
        self.assertError(self.me('garbage'), 401, 'token_not_valid')

    def test_deactivated_user_is_401(self):
        access = self.login().data['access']
        self.user.is_active = False
        self.user.save()
        self.assertError(self.me(access), 401, 'token_not_valid')

    def test_deactivated_organization_is_401(self):
        access = self.login().data['access']
        self.org.is_active = False
        self.org.save()
        self.assertError(self.me(access), 401, 'token_not_valid')


class ForgotPasswordTests(AuthTestCase):
    def forgot(self, email):
        return self.post('auth-password-forgot', {'email': email})

    def test_known_email_gets_a_link(self):
        response = self.forgot('WORKER@site.com')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['worker@site.com'])

        body = mail.outbox[0].body
        prefix = f'{settings.FRONTEND_URL}{settings.PASSWORD_RESET_PATH}?token='
        self.assertIn(prefix, body)
        raw_token = body.split(prefix, 1)[1].split()[0]
        # Only the hash is stored, never the token itself.
        stored = PasswordResetToken.objects.get(user=self.user)
        self.assertEqual(stored.token_hash, PasswordResetToken.hash(raw_token))
        self.assertNotIn(raw_token, stored.token_hash)
        self.assertTrue(stored.is_valid)

    def test_unknown_email_gets_the_same_answer_and_no_email(self):
        known = self.forgot('worker@site.com')
        unknown = self.forgot('nobody@site.com')
        self.assertEqual(unknown.status_code, 200)
        self.assertEqual(unknown.data, known.data)
        self.assertEqual(len(mail.outbox), 1)

    def test_inactive_account_or_organization_gets_no_email(self):
        self.user.is_active = False
        self.user.save()
        self.assertEqual(self.forgot('worker@site.com').status_code, 200)
        self.user.is_active = True
        self.user.save()
        self.org.is_active = False
        self.org.save()
        self.assertEqual(self.forgot('worker@site.com').status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

    def test_a_new_request_cancels_the_previous_link(self):
        self.forgot('worker@site.com')
        self.forgot('worker@site.com')
        self.assertEqual(PasswordResetToken.objects.filter(user=self.user).count(), 1)

    def test_email_failure_still_answers_200(self):
        with patch('apps.accounts.helpers.password_reset.send_mail', side_effect=OSError('smtp down')):
            with self.assertLogs('apps.accounts.helpers.password_reset', level='ERROR'):
                self.assertEqual(self.forgot('worker@site.com').status_code, 200)

    def test_bad_email_is_400(self):
        self.assertError(self.forgot('nope'), 400, 'invalid')

    def test_too_many_requests_is_429(self):
        with patch.object(ScopedRateThrottle, 'THROTTLE_RATES', {'password_forgot': '2/hour'}):
            codes = [self.forgot('nobody@site.com').status_code for _ in range(3)]
        self.assertEqual(codes, [200, 200, 429])


class RoleTests(AuthTestCase):
    """Roles and permission checks."""

    def make_user(self, email, role=None, **extra):
        return User.objects.create_user(email=email, password=PASSWORD, role=role, **extra)

    def auth(self, user):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.login(email=user.email).data['access']}")

    def test_seed_creates_the_default_roles_and_they_nest(self):
        codes = {key: set(role.permissions.values_list('code', flat=True)) for key, role in self.roles.items()}
        self.assertEqual(set(codes), {'owner', 'admin', 'manager', 'supervisor', 'safety_officer', 'viewer'})
        self.assertLess(codes['viewer'], codes['manager'])
        self.assertLess(codes['manager'] - {'alert::Decide', 'alert::ReadShadow'}, codes['admin'])
        self.assertLess(codes['admin'], codes['owner'])

    def test_each_role_adds_the_agreed_codes(self):
        codes = {key: set(role.permissions.values_list('code', flat=True)) for key, role in self.roles.items()}
        self.assertEqual({code for code in codes['viewer'] if not code.endswith(('::List', '::Read'))}, set())
        self.assertLessEqual({'user::List', 'user::Read', 'role::List', 'role::Read'}, codes['viewer'])
        self.assertEqual(codes['manager'] - codes['viewer'], {
            'alert::Resolve', 'alert::Decide', 'alert::ReadShadow', 'crane::Switch',
            'brand::Create', 'brand::Update', 'site::Create', 'site::Update',
            'camera::Create', 'camera::Update',
        })
        self.assertEqual(codes['admin'] - codes['manager'], {
            'organization::Update', 'user::Create', 'user::Update', 'user::Delete', 'brand::Delete', 'site::Delete',
            'camera::Delete', 'alert::Settings', 'report::Export',
        })
        self.assertEqual(codes['owner'] - codes['admin'], {'role::Create', 'role::Update', 'role::Delete'})

    def test_supervisor_marks_alerts_and_safety_officer_also_decides(self):
        codes = {key: set(role.permissions.values_list('code', flat=True)) for key, role in self.roles.items()}
        self.assertEqual(codes['supervisor'], {
            'alert::List', 'alert::Read', 'alert::ReadShadow', 'alert::Resolve', 'site::List', 'site::Read'})
        self.assertEqual(codes['safety_officer'] - codes['supervisor'], {'alert::Decide'})
        self.assertEqual({key for key in codes if 'alert::Decide' in codes[key]}, {'manager', 'safety_officer'})
        self.assertFalse([key for key in codes if 'alert::ReadSetup' in codes[key]])

    def test_reseeding_gives_existing_roles_only_the_new_permissions(self):
        Permission.objects.filter(code='alert::Decide').delete()
        manager = self.roles['manager']
        manager.permissions.remove(Permission.objects.get(code='crane::Switch'))
        call_command('seed_roles', stdout=StringIO())
        codes = set(manager.permissions.values_list('code', flat=True))
        self.assertIn('alert::Decide', codes)
        self.assertNotIn('crane::Switch', codes)

    def test_owner_never_gets_super_admin_only_codes(self):
        self.assertNotIn(FULL_ACCESS, self.roles['owner'].permissions.values_list('code', flat=True))

    def test_reseeding_keeps_admin_edits_unless_reset(self):
        viewer = self.roles['viewer']
        viewer.permissions.clear()
        call_command('seed_roles', stdout=StringIO())
        self.assertEqual(viewer.permissions.count(), 0)
        call_command('seed_roles', '--reset', stdout=StringIO())
        self.assertGreater(viewer.permissions.count(), 0)

    def test_user_without_role_has_nothing(self):
        user = self.make_user('none@site.com')
        self.assertEqual(user.permission_codes, frozenset())
        self.assertFalse(user.has_permission_code('dashboard::Read'))

    def test_role_grants_its_codes_only(self):
        user = self.make_user('viewer@site.com', role=self.roles['viewer'])
        self.assertTrue(user.has_permission_code('alert::Read'))
        self.assertFalse(user.has_permission_code('alert::Resolve'))

    def test_superuser_and_full_access_pass_everything(self):
        superuser = User.objects.create_superuser(email='root@site.com', password=PASSWORD)
        full = Role.objects.create(key='platform', name='Platform')
        full.permissions.set(Permission.objects.filter(code=FULL_ACCESS))
        platform = self.make_user('platform@site.com', role=full)
        for user in (superuser, platform):
            self.assertTrue(user.has_permission_code('anything::AtAll'))

    def test_inactive_user_has_no_permission(self):
        user = self.make_user('gone@site.com', role=self.roles['owner'], is_active=False)
        self.assertFalse(user.has_permission_code('dashboard::Read'))

    def test_check_with_no_code_refuses(self):
        user = self.make_user('owner@site.com', role=self.roles['owner'])
        request = type('Request', (), {'user': user})()
        self.assertFalse(HasPermission().has_permission(request, view=object()))

    def test_roles_list_needs_role_list(self):
        self.auth(self.make_user('none@site.com', role=Role.objects.create(key='none', name='No access')))
        self.assertError(self.client.get(reverse('role-list')), 403, 'permission_denied')
        self.assertError(self.client.get(reverse('permission-list')), 403, 'permission_denied')

    def test_roles_list_without_token_is_401(self):
        self.assertError(self.client.get(reverse('role-list')), 401, 'not_authenticated')

    def test_inactive_organization_is_signed_out_of_every_endpoint(self):
        self.auth(self.user)
        self.org.is_active = False
        self.org.save()
        self.assertError(self.client.get(reverse('role-list')), 401, 'token_not_valid')

    def test_roles_list_for_admin(self):
        self.make_user('viewer@site.com', role=self.roles['viewer'])
        self.auth(self.user)
        response = self.client.get(reverse('role-list'))
        self.assertEqual(response.status_code, 200)
        by_name = {role['name']: role for role in response.data}
        self.assertEqual(by_name['Viewer']['user_count'], 1)
        self.assertIn('dashboard::Read', by_name['Viewer']['permissions'])
        self.assertEqual(len(self.client.get(reverse('permission-list')).data), Permission.objects.count())
