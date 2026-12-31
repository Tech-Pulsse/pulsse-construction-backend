import hashlib
import secrets
import uuid

from django.conf import settings
from django.db import models
from django.db.models.functions import Lower

from core.models import TimeStampedModel

TOKEN_PREFIX = 'box_'


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode()).hexdigest()


class EdgeBox(TimeStampedModel):
    """An AI box on a branch (site). It calls the API with its own token.

    Only a SHA-256 hash of the token is stored: the raw token is shown once, when
    it is made or rotated, so a database leak cannot be used to pose as a box.
    """

    uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    branch = models.ForeignKey(
        'organizations.Branch',
        on_delete=models.PROTECT,  # a branch with AI boxes cannot be deleted
        related_name='edge_boxes',
    )
    name = models.CharField(max_length=255)
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    token_prefix = models.CharField(max_length=16, editable=False, help_text='Start of the token, to tell boxes apart')
    is_active = models.BooleanField(default=True, help_text='Inactive: its token is refused.')
    last_seen_at = models.DateTimeField(null=True, blank=True, editable=False)
    token_rotated_at = models.DateTimeField(null=True, blank=True, editable=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, related_name='+', null=True, blank=True,
    )

    class Meta:
        ordering = ['name']
        verbose_name = 'AI box'
        verbose_name_plural = 'AI boxes'
        constraints = [
            models.UniqueConstraint(Lower('name'), 'branch', name='unique_edge_box_name_per_branch'),
        ]

    def __str__(self):
        return f'{self.branch} / {self.name}'

    def set_new_token(self) -> str:
        """Give the box a new token (the old one stops working once saved). Returns the raw token."""
        raw_token = TOKEN_PREFIX + secrets.token_urlsafe(32)
        self.token_hash = hash_token(raw_token)
        self.token_prefix = raw_token[:12]
        return raw_token
