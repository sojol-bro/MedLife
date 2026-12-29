from io import StringIO
from unittest.mock import patch
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from .models import User


@override_settings(CMS_ENABLED=True, DEBUG=True)
class AdminAuthTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("cms@medlife.test", "cms@medlife.test", "StrongDemoPass!234")
        self.patient = User.objects.create_user("patient@medlife.test", "patient@medlife.test", "StrongDemoPass!234")
        self.client = APIClient(enforce_csrf_checks=True)

    def csrf(self):
        return self.client.get("/api/admin/session/").json()["csrf"]

    def login(self, email, password, csrf):
        return self.client.post("/api/admin/login/", {"email": email, "password": password},
                                format="json", HTTP_X_CSRFTOKEN=csrf)

    def test_admin_login_logout_and_session(self):
        token = self.csrf()
        self.assertFalse(self.client.get("/api/admin/session/").json()["authorized"])
        self.assertEqual(self.login(self.admin.email, "StrongDemoPass!234", token).status_code, 200)
        state = self.client.get("/api/admin/session/").json()
        self.assertTrue(state["authorized"])
        self.assertEqual(self.client.post("/api/admin/logout/", HTTP_X_CSRFTOKEN=state["csrf"]).status_code, 200)
        self.assertFalse(self.client.get("/api/admin/session/").json()["authorized"])

    def test_patient_and_invalid_login_rejected(self):
        token = self.csrf()
        self.assertEqual(self.login(self.patient.email, "StrongDemoPass!234", token).status_code, 403)
        self.assertEqual(self.login(self.admin.email, "incorrect", token).status_code, 403)
        self.assertEqual(self.client.get("/api/cms/pages/").status_code, 403)

    def test_csrf_required(self):
        self.csrf()
        self.assertEqual(self.client.post("/api/admin/login/", {"email": self.admin.email,
            "password": "StrongDemoPass!234"}, format="json").status_code, 403)

    def test_command_creates_only_new_superuser(self):
        with patch.dict("os.environ", {"MEDLIFE_ADMIN_EMAIL": "newcms@medlife.test",
                                     "MEDLIFE_ADMIN_PASSWORD": "AnotherStrongPass!234"}):
            call_command("create_cms_admin", stdout=StringIO())
            user = User.objects.get(email="newcms@medlife.test")
            self.assertTrue(user.is_superuser and user.is_staff)
            self.assertTrue(user.check_password("AnotherStrongPass!234"))
            with self.assertRaises(CommandError):
                call_command("create_cms_admin", stdout=StringIO())
