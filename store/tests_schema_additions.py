"""Preservation and lifecycle checks for the three new core timestamps."""
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase
from django.utils import timezone

from .models import AdminProfile, FAQ


class CoreRecordTimestampTests(TransactionTestCase):
    def test_migration_preserves_records_and_timestamps_follow_record_lifecycle(self):
        executor = MigrationExecutor(connection)
        before = [("store", "0011_align_core_schema")]
        after = executor.loader.graph.leaf_nodes("store")
        known_time = timezone.now() - timedelta(days=90)
        try:
            executor.migrate(before)
            old_apps = executor.loader.project_state(before).apps
            OldUser = old_apps.get_model("auth", "User")
            OldAdmin = old_apps.get_model("store", "AdminProfile")
            OldFAQ = old_apps.get_model("store", "FAQ")
            user = OldUser.objects.create(username="timestamp_legacy_staff", is_staff=True, date_joined=known_time)
            admin = OldAdmin.objects.create(user_id=user.pk, name="Preserved Admin", phone="9876543210",
                                            address="Preserved address", gender="F")
            answer = OldFAQ.objects.create(category="Electrical safety", question="Timestamp test question?",
                                           answer="Preserved answer", rules="cable", status=False)
            OldFAQ.objects.filter(pk=answer.pk).update(updated_at=known_time)
            MigrationExecutor(connection).migrate(after)

            migrated_admin = AdminProfile.objects.get(pk=admin.pk)
            self.assertEqual((migrated_admin.name, migrated_admin.phone, migrated_admin.address,
                              migrated_admin.gender, migrated_admin.user_id),
                             ("Preserved Admin", "9876543210", "Preserved address", "F", user.pk))
            self.assertEqual(migrated_admin.created_at, known_time)
            self.assertEqual(migrated_admin.updated_at, known_time)
            migrated_answer = FAQ.objects.get(pk=answer.pk)
            self.assertEqual((migrated_answer.category, migrated_answer.answer, migrated_answer.rules,
                              migrated_answer.status), ("Electrical safety", "Preserved answer", "cable", False))
            self.assertEqual(migrated_answer.created_at, known_time)
            self.assertEqual(migrated_answer.updated_at, known_time)

            created_time = timezone.now()
            with patch("django.utils.timezone.now", return_value=created_time):
                staff = get_user_model().objects.create_user(username="timestamp_new_staff", is_staff=True)
                new_admin = AdminProfile.objects.get(user=staff)
                new_answer = FAQ.objects.create(category="Advice", question="New timestamp question?", answer="New answer")
            self.assertEqual(new_admin.created_at, created_time)
            self.assertEqual(new_admin.updated_at, created_time)
            self.assertEqual(new_answer.created_at, created_time)
            self.assertEqual(new_answer.updated_at, created_time)
            updated_time = created_time + timedelta(hours=1)
            with patch("django.utils.timezone.now", return_value=updated_time):
                new_admin.phone = "9876543210"
                new_admin.save()
                new_answer.answer = "Updated answer"
                new_answer.save()
            for record in (new_admin, new_answer):
                record.refresh_from_db()
                self.assertEqual(record.created_at, created_time)
                self.assertEqual(record.updated_at, updated_time)

            with connection.cursor() as cursor:
                admin_columns = {field.name for field in connection.introspection.get_table_description(cursor, "admin")}
                chatbot_columns = {field.name for field in connection.introspection.get_table_description(cursor, "ai_chatbot")}
            self.assertEqual(len(admin_columns), 8)
            self.assertEqual(len(chatbot_columns), 8)
            self.assertIn("a_created_at", admin_columns)
            self.assertIn("a_updated_at", admin_columns)
            self.assertIn("chat_created_at", chatbot_columns)
        finally:
            MigrationExecutor(connection).migrate(after)
