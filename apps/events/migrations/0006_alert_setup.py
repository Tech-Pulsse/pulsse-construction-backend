from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('events', '0005_alert_decision'),
    ]

    operations = [
        migrations.AddField(
            model_name='alert',
            name='setup',
            field=models.BooleanField(db_default=False, default=False, help_text='Came during the pilot, before shadow mode: only for super admins'),
        ),
    ]
