# Adds stream fields to Camera. stream_id is unique, so it is added empty,
# filled with a fresh uuid per existing camera, then made unique and required.

import uuid

from django.db import migrations, models


def fill_stream_ids(apps, schema_editor):
    Camera = apps.get_model('cameras', 'Camera')
    for camera in Camera.objects.filter(stream_id__isnull=True).only('pk'):
        camera.stream_id = uuid.uuid4()
        camera.save(update_fields=['stream_id'])


class Migration(migrations.Migration):

    dependencies = [
        ('cameras', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='camera',
            name='meta',
            field=models.JSONField(blank=True, default=dict, help_text='Free extra details: model, IP, resolution...'),
        ),
        migrations.AddField(
            model_name='camera',
            name='stream_status',
            field=models.CharField(
                choices=[
                    ('active', 'Active'), ('inactive', 'Inactive'), ('connecting', 'Connecting'),
                    ('disconnected', 'Disconnected'), ('error', 'Error'), ('stopped', 'Stopped'), ('paused', 'Paused'),
                ],
                default='inactive',
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name='camera',
            name='stream_status_at',
            field=models.DateTimeField(blank=True, help_text='When the AI box last reported it', null=True),
        ),
        migrations.AddField(
            model_name='camera',
            name='stream_token_version',
            field=models.PositiveIntegerField(
                default=1, help_text='Raised by "rotate stream token": older viewing tokens stop working.',
            ),
        ),
        migrations.AddField(
            model_name='camera',
            name='stream_token_rotated_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='camera',
            name='stream_id',
            field=models.UUIDField(editable=False, null=True),
        ),
        migrations.RunPython(fill_stream_ids, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='camera',
            name='stream_id',
            field=models.UUIDField(
                default=uuid.uuid4,
                editable=False,
                help_text='Id of the stream on the streaming server. Not the camera uuid, so it can be shared with '
                          'players.',
                unique=True,
            ),
        ),
    ]
