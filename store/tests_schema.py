"""Regression coverage for the prefixed database schema and existing shop flows.

All data is synthetic and Django creates an isolated test database. These tests
never migrate or write the developer's db.sqlite3.
"""
from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

from django.apps import apps
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.hashers import make_password
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse

from .chat import faq_scores, words
from .forms import FAQForm
from .models import Category, FAQ, Order, OrderItem, Payment, Product, Profile, Review, Wishlist
from .views import can_review


PASSWORD = "Schema-compatibility-48!"


@override_settings(ALLOWED_HOSTS=["testserver"], PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class SchemaCompatibilityTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="schema_customer", email="schema@example.com", password=PASSWORD,
            first_name="Schema", last_name="Customer",
        )
        self.category = Category.objects.create(name="Schema electrical supplies")
        self.products = [
            Product.objects.create(category=self.category, name="Schema cable", brand="Example",
                                   description="Electrical cable", specs="Copper", price="123.45", stock=10),
            Product.objects.create(category=self.category, name="Schema switch", brand="Example",
                                   description="Electrical switch", specs="6 A", price="50.00", stock=8),
        ]

    def checkout(self):
        self.client.force_login(self.user)
        token = str(uuid4())
        session = self.client.session
        session["cart"] = {str(self.products[0].pk): 2, str(self.products[1].pk): 3}
        session["checkout_token"] = token
        session.save()
        response = self.client.post(reverse("checkout"), {
            "token": token, "expected_total": "396.90", "method": "COD",
            "phone": "9876543210", "line1": "12 Test Road",
            "line2": "", "city": "Pune", "state": "Maharashtra", "pincode": "411041",
            "save_details": "on",
        })
        self.assertEqual(response.status_code, 302)
        return Order.objects.get(token=token)

    def test_username_and_email_login_and_customer_registration(self):
        for identifier in (self.user.username, self.user.email.upper()):
            self.assertEqual(authenticate(username=identifier, password=PASSWORD), self.user)
        response = self.client.post(reverse("register"), {
            "full_name": "New Customer", "username": "new_schema_customer",
            "email": "new-schema@example.com", "password1": PASSWORD, "password2": PASSWORD,
            "phone": "9876543210",
        })
        self.assertEqual(response.status_code, 302)
        user = get_user_model().objects.get(username="new_schema_customer")
        self.assertTrue(user.check_password(PASSWORD))
        self.assertNotEqual(user.password, PASSWORD)
        self.assertFalse(user.is_staff)
        self.assertEqual(Profile.objects.get(user=user).phone, "9876543210")
        self.assertEqual(Profile.objects.get(user=user).name, "New Customer")
        self.assertNotContains(self.client.get(reverse("profile")), 'name="name"')

    def test_multi_item_checkout_and_saved_delivery_survive_column_mapping(self):
        order = self.checkout()
        self.assertEqual(order.user, self.user)
        self.assertEqual(order.name, "Schema Customer")
        self.assertEqual(order.total, Decimal("396.90"))
        self.assertEqual(order.status, "Confirmed")
        self.assertEqual(list(order.items.order_by("product_id").values_list("quantity", flat=True)), [2, 3])
        self.assertEqual(order.payment.method, "COD")
        self.assertEqual(order.payment.status, "Unpaid")
        self.assertEqual(order.payment.amount, order.total)
        self.assertIsNotNone(order.payment.created)
        self.assertEqual(Profile.objects.get(user=self.user).line1, "12 Test Road")
        self.assertEqual(list(Product.objects.order_by("pk").values_list("stock", flat=True)), [8, 5])
        self.assertEqual(self.client.get(reverse("order_detail", args=[order.pk])).status_code, 200)
        self.assertContains(self.client.get(reverse("receipt", args=[order.pk])), "Schema Customer")
        self.user.first_name = "Changed"
        self.user.save()
        self.assertContains(self.client.get(reverse("receipt", args=[order.pk])), "Schema Customer")
        other = get_user_model().objects.create_user(username="other_schema_customer", password=PASSWORD)
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse("order_detail", args=[order.pk])).status_code, 404)

    @override_settings(SECURE_CROSS_ORIGIN_OPENER_POLICY="same-origin")
    @patch("store.gateway.credentials", return_value=("rzp_test_example", "test-secret"))
    def test_razorpay_popup_policy_applies_only_when_checkout_can_open(self, credentials):
        self.client.force_login(self.user)
        order = Order.objects.create(user=self.user, token=uuid4(), total=Decimal("100.00"))
        payment = Payment.objects.create(order=order, method="Razorpay")
        url = reverse("gateway_page", args=[order.pk])
        header = "Cross-Origin-Opener-Policy"

        self.assertEqual(self.client.get(url)[header], "same-origin-allow-popups")
        self.assertEqual(self.client.get(reverse("home"))[header], "same-origin")

        payment.status = "Paid"
        payment.save(update_fields=["status"])
        self.assertEqual(self.client.get(url)[header], "same-origin")

    def test_cancel_returns_stock_once_and_paid_review_join_remains_valid(self):
        order = self.checkout()
        order.payment.status = "Paid"
        order.payment.save(update_fields=["status"])
        self.assertTrue(can_review(self.user, self.products[0]))
        order.payment.status = "Unpaid"
        order.payment.save(update_fields=["status"])
        for _ in range(2):
            self.assertEqual(self.client.post(reverse("order_cancel", args=[order.pk])).status_code, 302)
        order.refresh_from_db()
        self.assertEqual(order.status, "Cancelled")
        self.assertEqual(list(Product.objects.order_by("pk").values_list("stock", flat=True)), [10, 8])
        self.assertFalse(can_review(self.user, self.products[0]))

    def test_supporting_tables_and_faq_retrieval_still_join_core_records(self):
        Wishlist.objects.create(user=self.user, product=self.products[0])
        Review.objects.create(user=self.user, product=self.products[0], rating=5, body="Works well")
        self.assertEqual(Wishlist.objects.select_related("product", "user").get().product.name, "Schema cable")
        self.assertEqual(Review.objects.filter(product__category=self.category, user__email=self.user.email).count(), 1)
        faq = FAQ.objects.create(category="Cable advice", question="Which copper cable is available?",
                                 answer="See the copper cable product page.")
        self.assertEqual(faq_scores(words("copper cable"))[0][2].pk, faq.pk)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("wishlist")).status_code, 200)
        self.assertEqual(self.client.get(reverse("detail", args=[self.products[0].pk])).status_code, 200)

    def test_actual_database_columns_use_the_documented_prefixes(self):
        for model, prefix, references in (
            (Profile, "c_", set()), (Product, "p_", set()), (Order, "o_", set()),
            (Payment, "pay_", {"o_id"}), (FAQ, "chat_", set()),
        ):
            with self.subTest(model=model.__name__):
                with connection.cursor() as cursor:
                    names = {column.name for column in connection.introspection.get_table_description(
                        cursor, model._meta.db_table)}
                self.assertEqual(names, {field.column for field in model._meta.local_fields})
                self.assertTrue(all(name.startswith(prefix) or name in references for name in names), names)
                self.assertGreaterEqual(len(names), 6)
        self.assertEqual(Profile._meta.db_table, "customer")
        with connection.cursor() as cursor:
            tables = set(connection.introspection.table_names(cursor))
        self.assertIn("admin", tables)
        self.assertFalse(any("vendor" in table.lower() for table in tables))
        with connection.cursor() as cursor:
            admin_columns = {column.name for column in connection.introspection.get_table_description(cursor, "admin")}
        self.assertGreaterEqual(len(admin_columns), 6)
        self.assertTrue(all(name.startswith("a_") for name in admin_columns))

    def test_faq_rules_and_active_status_are_used_by_the_assistant(self):
        form = FAQForm({"category": "General", "question": "How do I choose a cable?",
                        "rules": "conductor", "answer": "Choose the correct cable rating.", "status": "on"})
        self.assertTrue(form.is_valid(), form.errors)
        active = form.save()
        inactive = FAQ.objects.create(category="General", question="Conductor guidance?",
                                      answer="An outdated answer.", rules="conductor", status=False)
        self.assertEqual([row[2].pk for row in faq_scores(words("conductor"))], [active.pk])
        self.assertEqual([row[2].pk for row in faq_scores(words("conductor"), [active, inactive])], [active.pk])
        before = active.updated_at
        active.rules = "conductor wiring"
        active.save()
        self.assertGreaterEqual(active.updated_at, before)
        staff = get_user_model().objects.create_user(username="schema_staff", password=PASSWORD, is_staff=True)
        self.client.force_login(staff)
        response = self.client.get(reverse("staff_faqs"))
        self.assertContains(response, f'name="faq{active.pk}-rules"')
        self.assertContains(response, f'name="faq{active.pk}-status"')


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class LegacySchemaMigrationTests(TransactionTestCase):
    """Exercise the migration with populated legacy tables, rather than an empty DB."""
    available_apps = None

    def test_legacy_records_and_relationships_are_preserved(self):
        executor = MigrationExecutor(connection)
        target = executor.loader.graph.leaf_nodes("store")
        old_target = [("store", "0010_restore_faq_payment_options")]
        self.assertNotEqual(target, old_target, "The schema change must include a migration")
        try:
            executor.migrate(old_target)
            legacy = executor.loader.project_state(old_target).apps
            User = legacy.get_model("auth", "User")
            get = lambda name: legacy.get_model("store", name)
            user = User.objects.create(username="legacy_schema_customer", email="legacy@example.com",
                                       password=make_password(PASSWORD))
            staff = User.objects.create(username="legacy_schema_admin", is_staff=True,
                                        password=make_password(PASSWORD))
            category = get("Category").objects.create(name="Legacy schema category")
            product = get("Product").objects.create(category_id=category.pk, name="Legacy schema cable",
                brand="Example", description="A preserved description", specs="Copper", price="12.50", stock=9)
            profile = get("Profile").objects.create(user_id=user.pk, name="Legacy Customer", phone="9876543210",
                                                    address="Preserved address", line1="12 Legacy Road")
            token = uuid4()
            order = get("Order").objects.create(user_id=user.pk, token=token, address="Original order address",
                                                  phone="9876543210", status="Confirmed", total="25.00")
            item = get("OrderItem").objects.create(order_id=order.pk, product_id=product.pk,
                                                     name=product.name, price="12.50", quantity=2)
            payment = get("Payment").objects.create(order_id=order.pk, method="COD", status="Unpaid")
            faq = get("FAQ").objects.create(category="Legacy advice", question="Legacy schema question?",
                                              answer="Preserved FAQ response")
            get("Wishlist").objects.create(user_id=user.pk, product_id=product.pk)
            get("Review").objects.create(user_id=user.pk, product_id=product.pk, rating=4, body="Preserved review")
            executor = MigrationExecutor(connection)
            executor.migrate(target)
            self.assertTrue(get_user_model().objects.get(pk=user.pk).check_password(PASSWORD))
            self.assertEqual(Profile.objects.get(pk=profile.pk).line1, "12 Legacy Road")
            self.assertEqual(Product.objects.get(pk=product.pk).price, Decimal("12.50"))
            self.assertEqual(Order.objects.get(pk=order.pk).user_id, user.pk)
            self.assertEqual(OrderItem.objects.get(pk=item.pk).product_id, product.pk)
            migrated_payment = Payment.objects.get(pk=payment.pk)
            self.assertEqual(migrated_payment.order_id, order.pk)
            self.assertEqual(migrated_payment.amount, Decimal("25.00"))
            self.assertEqual(migrated_payment.created, Order.objects.get(pk=order.pk).created)
            self.assertEqual(FAQ.objects.get(pk=faq.pk).answer, "Preserved FAQ response")
            self.assertEqual(Wishlist.objects.get(user_id=user.pk).product_id, product.pk)
            self.assertEqual(Review.objects.get(user_id=user.pk).rating, 4)
            admin_models = [model for model in apps.get_app_config("store").get_models()
                            if model._meta.db_table == "admin"]
            self.assertEqual(len(admin_models), 1)
            self.assertTrue(admin_models[0].objects.filter(user_id=staff.pk).exists())
        finally:
            # Restore the schema even if a preservation assertion fails.
            MigrationExecutor(connection).migrate(target)
