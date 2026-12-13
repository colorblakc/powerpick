"""Diagram labels map to real records while multi-item orders stay supported."""
from decimal import Decimal
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import AdminProfile, Category, FAQ, Order, OrderItem, Payment, Product, Profile


class DiagramAliasTests(TestCase):
    def test_staff_contact_fields_survive_avatar_changes(self):
        admin = get_user_model().objects.create_user(username="operator", is_staff=True)
        self.client.force_login(admin)
        url = reverse("staff_me")
        self.assertContains(self.client.get(url), 'name="gender"')
        details = {"first_name": "Asha", "last_name": "Patil", "email": "asha@example.com",
                   "gender": "F", "phone": "+91 98765 43210", "address": "12 Market Road"}
        self.assertEqual(self.client.post(url, details).status_code, 302)
        self.assertEqual(self.client.post(reverse("update_avatar"), {"avatar": "b1"}).status_code, 302)
        profile = AdminProfile.objects.get(user=admin)
        self.assertEqual((profile.a_gender, profile.a_phone, profile.a_addrs),
                         ("F", "9876543210", "12 Market Road"))

    def test_staff_can_edit_customer_gender_without_delivery_address(self):
        users = get_user_model().objects
        admin = users.create_user(username="operator", is_staff=True)
        customer = users.create_user(username="shopper")
        profile = Profile.objects.create(user=customer, gender="F")
        self.client.force_login(admin)
        url = reverse("staff_customer", args=[customer.pk])
        self.assertContains(self.client.get(url), '<option value="F" selected>Female</option>', html=True)
        response = self.client.post(url, {"first_name": "Sam", "last_name": "Patil",
                                          "email": "sam@example.com", "gender": "X"})
        self.assertEqual(response.status_code, 302)
        profile.refresh_from_db()
        self.assertEqual(profile.c_gender, "X")

    def test_customer_can_save_gender_at_registration_and_clear_it_in_profile(self):
        data = {"first_name": "Asha", "last_name": "Patil", "email": "asha@example.com",
                "username": "asha", "password1": "BlueCircuit42", "password2": "BlueCircuit42",
                "gender": "F"}
        response = self.client.post(reverse("register"), data)
        self.assertEqual(response.status_code, 302)
        profile = Profile.objects.get(user__username="asha")
        self.assertEqual(profile.c_gender, "F")

        details = dict(section="person", first_name="Asha", last_name="Patil", email="asha@example.com")
        response = self.client.post(reverse("profile"), dict(details, gender="invalid"))
        self.assertContains(response, "Select a valid choice")
        profile.refresh_from_db()
        self.assertEqual(profile.c_gender, "F")

        response = self.client.post(reverse("profile"), dict(details, gender=""))
        self.assertEqual(response.status_code, 302)
        profile.refresh_from_db()
        self.assertEqual(profile.c_gender, "")

    def test_auth_records_and_product_labels(self):
        user = get_user_model().objects.create_user(username="staff", email="staff@example.com", password="some pass", is_staff=True)
        admin = AdminProfile.objects.get(user=user)
        admin.a_gender = "F"
        self.assertEqual(admin.a_login_id, user.pk)
        self.assertEqual(admin.a_email, user.email)
        self.assertEqual(admin.a_password, user.password)
        self.assertEqual(admin.gender, "F")
        customer = get_user_model().objects.create_user(username="shopper", email="shop@example.com")
        profile = Profile.objects.create(user=customer, gender="M")
        self.assertEqual((profile.c_login_id, profile.c_email, profile.c_gender), (customer.pk, customer.email, "M"))
        category = Category.objects.create(name="Accessories")
        product = Product.objects.create(category=category, name="Test", brand="A", description="Cable", specs="", price="2.00", stock=5)
        self.assertEqual((product.p_id, product.p_category, product.p_stock), (product.pk, category.pk, 5))
        faq = FAQ.objects.create(question="Why?", answer="Because", rules="why")
        self.assertEqual((faq.chat_id, faq.chat_question, faq.chat_response), (faq.pk, "Why?", "Because"))
        order = Order.objects.create(user=customer, token=uuid4(), address="Here", phone="123", total=Decimal("4.00"))
        OrderItem.objects.create(order=order, product=product, name="Test", price="2.00", quantity=2)
        payment = Payment.objects.create(order=order, method="COD")
        self.assertEqual((order.c_id, order.o_quantity, order.p_id), (profile.pk, 2, product.pk))
        self.assertEqual((payment.c_id, payment.o_id, payment.pay_amount), (profile.pk, order.pk, order.total))
        OrderItem.objects.create(order=order, product=product, name="Other", price="1.00", quantity=1)
        self.assertEqual(order.o_quantity, 3)
        self.assertIsNone(order.p_id)
