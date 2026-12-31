from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('organizations', '0005_organization_opening_hours'),
    ]

    operations = [
        migrations.AddField(
            model_name='branch',
            name='pilot_from',
            field=models.DateTimeField(blank=True, help_text='The pilot (first trial on the site) starts at this time.', null=True),
        ),
        migrations.AddField(
            model_name='branch',
            name='pilot_until',
            field=models.DateTimeField(blank=True, help_text='The pilot ends at this time.', null=True),
        ),
        migrations.AddField(
            model_name='branch',
            name='shadow_from',
            field=models.DateTimeField(blank=True, help_text='Shadow mode starts at this time. Null: at once.', null=True),
        ),
    ]
