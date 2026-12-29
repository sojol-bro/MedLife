from unittest.mock import patch
from uuid import UUID
from datetime import timedelta

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from .directory_api import mirror
from .models import Branch, DirectoryAssignment, Doctor, User
from .services import schedule
from .supabase_gateway import rest


@override_settings(DEBUG=True, SUPABASE_BRANCH_MAP="Dhaka:BR001", SUPABASE_URL="https://example.supabase.co")
class DirectoryTests(TestCase):
    def setUp(self):
        self.branch = Branch.objects.create(name="Dhaka", address="Fictional")
        self.manager = User.objects.create_user("manager@medlife.test", "manager@medlife.test", "DemoPass!234", role="manager", branch=self.branch)
        self.patient = User.objects.create_user("patient@medlife.test", "patient@medlife.test", "DemoPass!234", role="patient")
        self.client = APIClient(enforce_csrf_checks=True)
        self.client.force_login(self.manager)
        session = self.client.session
        session["demo_verified"] = True
        session.save()
        self.csrf = self.client.get("/api/home/").json()["csrf"]

    def test_missing_server_key_is_clear_and_local_demo_remains_available(self):
        response = self.client.get("/api/cms/doctors/")
        self.assertEqual(response.status_code, 503)
        self.assertIn("SUPABASE_SECRET_KEY", response.json()["detail"])
        self.assertEqual(self.client.get("/api/home/").status_code, 200)

    def test_only_manager_with_verified_session_can_access_directory(self):
        self.client.force_login(self.patient)
        self.assertEqual(self.client.get("/api/cms/staff/").status_code, 403)
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get("/api/cms/staff/").status_code, 403)

    @patch("clinic.directory_api.rest")
    def test_other_branch_staff_cannot_be_changed(self, gateway):
        gateway.side_effect = [[{"id": 1}], []]
        response = self.client.patch("/api/cms/staff/42/", {"is_active": False}, format="json", HTTP_X_CSRFTOKEN=self.csrf)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(gateway.call_count, 2)
        self.assertEqual(gateway.call_args.args[1]["branch_id"], "eq.1")

    @patch("clinic.directory_api.rest")
    def test_staff_create_uses_manager_branch_and_no_auth_account(self, gateway):
        def service(table, params=None, method="GET", payload=None):
            if table == "branches":
                return [{"id": 1}]
            if table == "staff_directory" and method == "POST":
                self.assertEqual(payload["branch_id"], 1)
                self.assertTrue(payload["staff_code"].startswith("STF-"))
                return [{"id": 12, **payload}]
            return []
        gateway.side_effect = service
        response = self.client.post("/api/cms/staff/", {"full_name": "Fictional Receptionist", "role": "reception", "email": "reception@example.org", "phone": "01000000000"}, format="json", HTTP_X_CSRFTOKEN=self.csrf)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(User.objects.count(), 2)

    def test_mirror_cannot_be_used_as_login(self):
        row = {"id": 28, "full_name": "Dr Fictional", "specialization": "Cardiology", "is_active": True}
        mirror(row, True, "Cardiology")
        doctor = Doctor.objects.get(supabase_id=28)
        self.assertTrue(doctor.is_active)
        self.assertFalse(doctor.account.is_active)
        self.assertFalse(doctor.account.has_usable_password())
        mirror(row, False, "Cardiology")
        self.assertFalse(Doctor.objects.get(pk=doctor.pk).is_active)

    def test_inactive_branch_assignment_hides_slots(self):
        doctor = mirror({"id": 29, "full_name": "Dr Fictional", "specialization": "Cardiology", "is_active": True}, True, "Cardiology")
        assignment = DirectoryAssignment.objects.create(doctor=doctor, branch=self.branch, fee=500, is_active=True)
        schedule(doctor, self.branch, timezone.now() + timedelta(hours=1), 1, 500)
        self.assertEqual(len(self.client.get("/api/home/").json()["slots"]), 1)
        assignment.is_active = False
        assignment.save()
        self.assertEqual(len(self.client.get("/api/home/").json()["slots"]), 0)

    @patch("clinic.directory_api.rest")
    def test_doctor_remove_deactivates_only_own_branch(self, gateway):
        profile = {"id": 28, "full_name": "Dr Fictional", "specialization": "Cardiology", "is_active": True}
        assignment = {"id": 16, "doctor_id": 28, "branch_id": 1, "consultation_fee": 500, "is_active": True}
        def service(table, params=None, method="GET", payload=None):
            if table == "branches": return [{"id": 1}]
            if table == "doctors": return [profile]
            if table == "doctor_branches" and method == "PATCH":
                self.assertEqual(payload, {"is_active": False})
                return [{**assignment, "is_active": False}]
            if table == "doctor_branches" and params.get("branch_id"):
                return [assignment]
            if table == "doctor_branches":
                return [{"is_active": False}, {"is_active": True}]
            return []
        gateway.side_effect = service
        response = self.client.delete("/api/cms/doctors/28/", HTTP_X_CSRFTOKEN=self.csrf)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(Doctor.objects.get(supabase_id=28).is_active)
        self.assertFalse(DirectoryAssignment.objects.get(doctor__supabase_id=28, branch=self.branch).is_active)
        self.assertNotIn("DELETE", [call.kwargs.get("method", call.args[2] if len(call.args) > 2 else "GET") for call in gateway.call_args_list])


class KeyHeaderTests(TestCase):
    @override_settings(SUPABASE_URL="https://example.supabase.co", SUPABASE_SECRET_KEY="sb_secret_fictional", SUPABASE_SERVICE_ROLE_KEY="")
    @patch("clinic.supabase_gateway._send", return_value=[])
    def test_modern_key_uses_only_apikey(self, send):
        rest("doctors")
        self.assertEqual(send.call_args.args[1]["apikey"], "sb_secret_fictional")
        self.assertNotIn("Authorization", send.call_args.args[1])

    @override_settings(SUPABASE_URL="https://example.supabase.co", SUPABASE_SECRET_KEY="", SUPABASE_SERVICE_ROLE_KEY="eyJ.fictional.jwt")
    @patch("clinic.supabase_gateway._send", return_value=[])
    def test_legacy_jwt_uses_bearer(self, send):
        rest("doctors")
        self.assertEqual(send.call_args.args[1]["Authorization"], "Bearer eyJ.fictional.jwt")


@override_settings(DEBUG=False, SUPABASE_URL="https://example.supabase.co", SUPABASE_PUBLISHABLE_KEY="sb_publishable_fictional")
class VerifiedIdentityTests(TestCase):
    def test_staff_sign_in_requires_verified_supabase_identity_and_local_role(self):
        branch = Branch.objects.create(name="Dhaka", address="Fictional")
        uid = UUID("d7a8dd0e-e8c6-47a7-891c-1931c101e9d1")
        manager = User(username="manager@example.org", email="manager@example.org", role="manager", branch=branch, supabase_id=uid)
        manager.set_unusable_password()
        manager.save()
        client = APIClient(enforce_csrf_checks=True)
        csrf = client.get("/api/home/").json()["csrf"]
        with patch("clinic.identity.auth_request", side_effect=[{"access_token": "fictional-user-token"}, {"id": str(uid), "email": manager.email}]):
            response = client.post("/api/auth/", {"mode": "login", "email": manager.email, "password": "FictionalPass!234"}, format="json", HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["role"], "manager")
        self.assertEqual(client.session["supabase_verified_id"], str(uid))

    def test_demo_password_fallback_is_disabled_in_production(self):
        User.objects.create_user("manager@medlife.test", "manager@medlife.test", "FictionalPass!234", role="manager")
        client = APIClient(enforce_csrf_checks=True)
        csrf = client.get("/api/home/").json()["csrf"]
        response = client.post("/api/auth/", {"mode": "login", "email": "manager@medlife.test", "password": "FictionalPass!234"}, format="json", HTTP_X_CSRFTOKEN=csrf)
        self.assertNotEqual(response.status_code, 200)
