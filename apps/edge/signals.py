"""
Raise a site's config version (helpers/config_version.py) whenever something in the
AI box config changes, whatever made the change: API, admin, bulk save or a command.

    Camera      any save or delete (except the box's own status reports); a move raises both sites
    Zone        any save or delete (shape, services, crane switch...)
    Section     rename or delete (cameras show their section's name)
    Branch      name, time zone, hours, holidays, special hours, shadow mode, active
    Organization time zone, hours (sites without their own)
    EdgeBox     rename or move (the config names the box)

Address, manager, capacity and similar branch details do not raise it.
"""

from django.db.models import Q
from django.db.models.signals import post_delete, post_init, post_save
from django.dispatch import receiver

from apps.cameras.models import Camera, Zone
from apps.edge.models import EdgeBox
from apps.organizations.models import Branch, Organization, Section

from .helpers.config_version import bump_config_version

# Fields that change often without touching the box config.
CAMERA_RUNTIME_FIELDS = {'stream_status', 'stream_status_at', 'stream_token_version', 'stream_token_rotated_at',
                         'updated_at'}
EDGE_BOX_RUNTIME_FIELDS = {'last_seen_at', 'token_hash', 'token_prefix', 'token_rotated_at', 'updated_at'}
WATCHED = {
    Branch: (
        'name', 'time_zone', 'opening_hours', 'holiday_schedule', 'special_hours', 'shadow_from', 'shadow_until',
        'is_active',
    ),
    Organization: ('time_zone', 'opening_hours'),
    Section: ('name',),
    EdgeBox: ('name', 'branch_id'),
    Camera: ('branch_id',),
}


def _snapshot(instance):
    return tuple(getattr(instance, field) for field in WATCHED[type(instance)])


def _remember(sender, instance, **kwargs):
    # A row loaded with .only()/.defer() is skipped: reading a missing field would query again.
    # Without a snapshot any save counts as a change, which only costs one extra raise.
    if not instance.get_deferred_fields().intersection(WATCHED[sender]):
        instance._config_snapshot = _snapshot(instance)


for _model in WATCHED:
    post_init.connect(_remember, sender=_model, dispatch_uid=f'edge-config-snapshot-{_model.__name__}')


def _changed(instance, created):
    """(changed?, the values as they were loaded). New rows count as changed."""
    before = getattr(instance, '_config_snapshot', None)
    instance._config_snapshot = _snapshot(instance)
    return created or before != instance._config_snapshot, before


def _only_runtime(update_fields, runtime):
    return update_fields is not None and set(update_fields) <= runtime


@receiver(post_save, sender=Camera, dispatch_uid='edge-config-camera-save')
def camera_saved(sender, instance, created, update_fields=None, **kwargs):
    if _only_runtime(update_fields, CAMERA_RUNTIME_FIELDS):
        return
    _, before = _changed(instance, created)
    old_branch_id = before[0] if before else None
    bump_config_version(instance.branch_id, old_branch_id)


@receiver(post_delete, sender=Camera, dispatch_uid='edge-config-camera-delete')
def camera_deleted(sender, instance, **kwargs):
    bump_config_version(instance.branch_id)


@receiver(post_save, sender=Zone, dispatch_uid='edge-config-zone-save')
@receiver(post_delete, sender=Zone, dispatch_uid='edge-config-zone-delete')
def zone_changed(sender, instance, **kwargs):
    # Looked up, not read from instance.camera: during a camera delete the camera may be going.
    branch_id = Camera.objects.filter(pk=instance.camera_id).values_list('branch_id', flat=True).first()
    bump_config_version(branch_id)


@receiver(post_save, sender=Section, dispatch_uid='edge-config-section-save')
def section_saved(sender, instance, created, **kwargs):
    changed, _ = _changed(instance, created)
    if changed and not created:  # a new section has no cameras yet
        bump_config_version(instance.branch_id)


@receiver(post_delete, sender=Section, dispatch_uid='edge-config-section-delete')
def section_deleted(sender, instance, **kwargs):
    # Its cameras lose their section through an SQL update, which sends no camera signal.
    bump_config_version(instance.branch_id)


@receiver(post_save, sender=Branch, dispatch_uid='edge-config-branch-save')
def branch_saved(sender, instance, created, **kwargs):
    changed, _ = _changed(instance, created)
    if changed and not created:  # a new branch starts at version 1
        bump_config_version(instance.pk)


@receiver(post_save, sender=Organization, dispatch_uid='edge-config-organization-save')
def organization_saved(sender, instance, created, **kwargs):
    changed, before = _changed(instance, created)
    if not changed or created:
        return
    affected = Q()
    if before is None or before[0] != instance.time_zone:
        affected |= Q(time_zone='')
    if before is None or before[1] != instance.opening_hours:
        affected |= Q(opening_hours__isnull=True)
    bump_config_version(*instance.branches.filter(affected).values_list('pk', flat=True))


@receiver(post_save, sender=EdgeBox, dispatch_uid='edge-config-box-save')
def edge_box_saved(sender, instance, created, update_fields=None, **kwargs):
    if _only_runtime(update_fields, EDGE_BOX_RUNTIME_FIELDS):
        return
    changed, before = _changed(instance, created)
    if changed and not created:
        bump_config_version(instance.branch_id, before[1] if before else None)
