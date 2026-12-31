import hashlib
import secrets

from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.utils import timezone
from django.utils.functional import cached_property

from core.models import TimeStampedModel


class UserManager(BaseUserManager):
    """Users sign in with their email address, not a username."""

    use_in_migrations = True

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('The email address must be set.')
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        if extra_fields.get('is_staff') is not True:
            raise ValueError('A superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('A superuser must have is_superuser=True.')
        return self.create_user(email, password, **extra_fields)


FULL_ACCESS = 'system::FullAccess'


class Permission(TimeStampedModel):
    """
    One thing a user may do, named by a code such as 'alert::Resolve'.

    The list is fixed by the code (apps/accounts/permission_catalog.py) and loaded
    with `manage.py seed_roles`; it is not created through the API. Not Django's own
    auth Permission: that one is per-model and is not used for the API.
    """

    code = models.CharField(max_length=100, unique=True, help_text="e.g. 'alert::Resolve'")
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=50, blank=True, help_text="Group for display, e.g. 'alerts'")
    is_super_admin_only = models.BooleanField(
        default=False,
        help_text='Only a superuser may put this permission on a role.',
    )

    class Meta:
        ordering = ['category', 'code']

    def __str__(self):
        return f'{self.name} ({self.code})'


class Role(TimeStampedModel):
    """A named set of permissions (owner, admin, manager, viewer, or custom).

    `key` is the stable id the frontend checks (`"admin"`); `name` is the label it
    shows (`"Admin"`) and may be renamed freely.
    """

    key = models.SlugField(max_length=50, unique=True, help_text="Stable id for code, e.g. 'admin'")
    name = models.CharField(max_length=100, unique=True, help_text="Label shown to users, e.g. 'Admin'")
    description = models.TextField(blank=True)
    permissions = models.ManyToManyField(Permission, related_name='roles', blank=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class User(AbstractUser):
    """Custom user, keyed on email. Defined from day one so it never needs a risky swap later."""

    username = None
    email = models.EmailField('email address', unique=True)
    role = models.ForeignKey(
        Role,
        on_delete=models.SET_NULL,  # deleting a role leaves its users with no access, not deleted
        related_name='users',
        null=True,
        blank=True,
    )
    organization = models.ForeignKey(
        'organizations.Organization',
        on_delete=models.PROTECT,  # an organization with users cannot be deleted by accident
        related_name='users',
        null=True,
        blank=True,
        help_text='Empty only for platform administrators.',
    )

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        verbose_name = 'user'
        verbose_name_plural = 'users'

    def __str__(self):
        return self.email

    def save(self, *args, **kwargs):
        # Login looks emails up exactly, so store them in one case whatever path
        # created the user (API, admin form, createsuperuser).
        if self.email:
            self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    @property
    def role_label(self):
        if self.role_id:
            return self.role.name
        return 'Super admin' if self.is_superuser else None

    @property
    def role_description(self):
        if self.role_id:
            return self.role.description
        return 'Runs the whole platform: every organization, its users and settings.' if self.is_superuser else ''

    @cached_property
    def permission_codes(self) -> frozenset:
        """Every permission code this user holds. Cached for the life of this object,
        which for an API call is one request."""
        if self.is_superuser:
            return frozenset(Permission.objects.values_list('code', flat=True))
        if self.role_id is None:
            return frozenset()
        return frozenset(self.role.permissions.values_list('code', flat=True))

    def has_permission_code(self, code: str) -> bool:
        """True if the user may do `code`. Superusers and FullAccess holders may do anything."""
        if not self.is_active:
            return False
        if self.is_superuser:
            return True
        codes = self.permission_codes
        return FULL_ACCESS in codes or code in codes


class PasswordResetToken(models.Model):
    """A one-time password reset link.

    Only a SHA-256 hash of the token is stored: the raw token exists only in the
    email, so a database leak cannot be used to reset anyone's password.
    """

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='password_reset_tokens')
    token_hash = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Password reset for {self.user}'

    @staticmethod
    def hash(raw_token: str) -> str:
        return hashlib.sha256(raw_token.encode()).hexdigest()

    @classmethod
    def issue(cls, user) -> str:
        """Create a token for `user` (cancelling their unused ones). Returns the raw token."""
        cls.objects.filter(user=user, used_at__isnull=True).delete()
        raw_token = secrets.token_urlsafe(32)
        cls.objects.create(
            user=user,
            token_hash=cls.hash(raw_token),
            expires_at=timezone.now() + settings.PASSWORD_RESET_TOKEN_LIFETIME,
        )
        return raw_token

    @property
    def is_valid(self) -> bool:
        return self.used_at is None and timezone.now() < self.expires_at
