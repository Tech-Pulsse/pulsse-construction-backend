from django.db import migrations

OLD = 'Site supervisor: handles alerts, adds and edits brands, sites and cameras.'
NEW = 'Runs the site: handles alerts, adds and edits brands, sites and cameras.'


def update(apps, old, new):
    apps.get_model('accounts', 'Role').objects.filter(key='manager', description=old).update(description=new)


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0005_shorter_role_names'),
    ]

    operations = [
        migrations.RunPython(
            lambda apps, schema_editor: update(apps, OLD, NEW),
            lambda apps, schema_editor: update(apps, NEW, OLD),
        ),
    ]
