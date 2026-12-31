from django.db import migrations, models

NAMES = {'owner': ('Contractor owner', 'Owner'), 'admin': ('Contractor admin', 'Admin')}


def rename(apps, old, new):
    Role = apps.get_model('accounts', 'Role')
    for key, names in NAMES.items():
        if not Role.objects.filter(name=names[new]).exists():
            Role.objects.filter(key=key, name=names[old]).update(name=names[new])


def shorten(apps, schema_editor):
    rename(apps, 0, 1)


def restore(apps, schema_editor):
    rename(apps, 1, 0)


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0004_user_organization_alter_role_name_passwordresettoken'),
    ]

    operations = [
        migrations.AlterField(
            model_name='role',
            name='name',
            field=models.CharField(help_text="Label shown to users, e.g. 'Admin'", max_length=100, unique=True),
        ),
        migrations.RunPython(shorten, restore),
    ]
