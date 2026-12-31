from django.db import migrations

OLD = 'Sees alerts and marks them as fixed or false alarm.'
NEW = 'Marks alerts and makes the final decision on them.'


def update(apps, old, new):
    roles = apps.get_model('accounts', 'Role').objects
    roles.filter(key='safety_officer', description=old).update(description=new)


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0006_site_manager_description'),
    ]

    operations = [
        migrations.RunPython(
            lambda apps, schema_editor: update(apps, OLD, NEW),
            lambda apps, schema_editor: update(apps, NEW, OLD),
        ),
    ]
