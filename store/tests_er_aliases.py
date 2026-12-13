"""Diagram labels map to real records while multi-item orders stay supported."""
from decimal import Decimal
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase

from .models import AdminProfile, Category, FAQ, Order, OrderItem, Payment, Product, Profile


class DiagramAliasTests(TestCase):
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
