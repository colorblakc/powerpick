from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class AdministratorRegistrationTests(TestCase):
    def test_request_requires_designated_admin_approval(self):
        User = get_user_model()
        owner = User.objects.create_user(username="owner", password="owner-pass-48", is_staff=True)
        other = User.objects.create_user(username="otherstaff", password="other-pass-48", is_staff=True)
        data = {"first_name": "New", "last_name": "Manager", "email": "manager@example.com",
                "username": "newmanager", "password1": "Secure-654321!", "password2": "Secure-654321!",
                "phone": ""}
        self.assertEqual(self.client.post(reverse("admin_register"), data).status_code, 302)
        applicant = User.objects.get(username="newmanager")
        self.assertFalse(applicant.is_active)
        self.assertFalse(applicant.is_staff)
        self.assertFalse(self.client.login(username="newmanager", password=data["password1"]))
        with patch.dict("os.environ", {"STAFF_USERNAME": "owner"}):
            self.client.force_login(other)
            self.assertEqual(self.client.post(reverse("staff_application_approve", args=[applicant.pk])).status_code, 403)
            self.assertEqual(self.client.post(reverse("staff_customer_toggle", args=[applicant.pk])).status_code, 404)
            self.client.force_login(owner)
            self.assertContains(self.client.get(reverse("staff_applications")), "newmanager")
            self.assertEqual(self.client.post(reverse("staff_application_approve", args=[applicant.pk])).status_code, 302)
        applicant.refresh_from_db()
        self.assertTrue(applicant.is_active)
        self.assertTrue(applicant.is_staff)
        self.assertFalse(applicant.is_superuser)
        self.assertTrue(self.client.login(username="newmanager", password=data["password1"]))

    def test_customer_registration_does_not_require_approval(self):
        data = {"first_name": "New", "last_name": "Customer", "email": "customer@example.com",
                "username": "newcustomer", "password1": "Secure-654321!", "password2": "Secure-654321!",
                "phone": ""}
        self.assertEqual(self.client.post(reverse("register"), data).status_code, 302)
        customer = get_user_model().objects.get(username="newcustomer")
        self.assertTrue(customer.is_active)
        self.assertFalse(customer.is_staff)
        self.assertEqual(int(self.client.session["_auth_user_id"]), customer.pk)
