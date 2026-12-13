"""Add real record timestamps without changing existing core values or IDs."""
from django.db import migrations, models
from django.utils import timezone


def backfill_known_timestamps(apps, schema_editor):
    """Use existing account/answer timestamps as the legacy baseline.

    Older records did not store their creation date. Account join time is the
    earliest known staff-account timestamp; FAQ updated_at is the known answer
    timestamp. Subsequent records receive their actual creation time normally.
    """
    alias = schema_editor.connection.alias
    AdminProfile = apps.get_model("store", "AdminProfile")
    FAQ = apps.get_model("store", "FAQ")
    for profile in AdminProfile.objects.using(alias).select_related("user").iterator():
        AdminProfile.objects.using(alias).filter(pk=profile.pk).update(
            created_at=profile.user.date_joined, updated_at=profile.user.date_joined)
    for answer in FAQ.objects.using(alias).iterator():
        FAQ.objects.using(alias).filter(pk=answer.pk).update(created_at=answer.updated_at)


class Migration(migrations.Migration):
    dependencies = [("store", "0011_align_core_schema")]
    operations = [
        migrations.AddField(
            model_name="adminprofile", name="created_at",
            field=models.DateTimeField(auto_now_add=True, db_column="a_created_at", default=timezone.now),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="adminprofile", name="updated_at",
            field=models.DateTimeField(auto_now=True, db_column="a_updated_at"),
        ),
        migrations.AddField(
            model_name="faq", name="created_at",
            field=models.DateTimeField(auto_now_add=True, db_column="chat_created_at", default=timezone.now),
            preserve_default=False,
        ),
        migrations.RunPython(backfill_known_timestamps, migrations.RunPython.noop),
    ]
