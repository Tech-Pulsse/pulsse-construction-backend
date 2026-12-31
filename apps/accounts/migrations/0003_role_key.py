"""Add Role.key, filled from each existing role's name ('Owner' -> 'owner')."""

from django.db import migrations, models
from django.utils.text import slugify


def fill_keys(apps, schema_editor):
    Role = apps.get_model('accounts', 'Role')
    taken = set()
    for role in Role.objects.order_by('id'):
        key = slugify(role.name)[:40] or 'role'
        if key in taken:
            key = f'{key}-{role.id}'
        taken.add(key)
        role.key = key
        role.save(update_fields=['key'])


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0002_permission_role_user_role'),
    ]

    operations = [
        migrations.AddField(
            model_name='role',
            name='key',
            # No index yet: the AlterField below adds the unique one. (A SlugField is
            # indexed by default, and both would create the same _like index.)
            field=models.SlugField(max_length=50, null=True, db_index=False),
        ),
        migrations.RunPython(fill_keys, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='role',
            name='key',
            field=models.SlugField(help_text="Stable id for code, e.g. 'admin'", max_length=50, unique=True),
        ),
    ]
