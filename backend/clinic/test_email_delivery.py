from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import StringIO
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.models import Permission
from django.core import mail
from django.core.management import call_command, CommandError
from django.db import connections, transaction
from django.test import TransactionTestCase, override_settings
from django.utils import timezone
from . import tests as fixtures
from .email_delivery import deliver_one, enqueue
from .models import BookingEmail, Visit, Report


@override_settings(BOOKING_EMAILS=True, EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class EmailDeliveryTests(TransactionTestCase):
    account = fixtures.Operations.account
    client_for = fixtures.Operations.client_for
    post = fixtures.Operations.post

    def setUp(self):
        fixtures.Operations.setUp(self)
        self.user = self.users[0]
        self.user.email = "patient@example.org"
        self.user.save()

    def booking(self, key=None):
        self.assertEqual(self.post(self.user, "Book", key, slot=self.slot.pk), 200)
        return Visit.objects.get()

    def test_confirmation_and_idempotency(self):
        key = uuid4()
        v = self.booking(key)
        self.booking(key)
        self.assertEqual(len(mail.outbox), 0)
        self.assertTrue(deliver_one())
        self.assertFalse(deliver_one())
        self.assertEqual(len(mail.outbox), 1)
        msg = mail.outbox[0]
        self.assertIn(f"Appointment #{v.pk}", msg.body)
        self.assertIn("/#/Appointments", msg.body)
        self.assertIn("View Appointment", msg.alternatives[0].content)
        self.assertEqual(BookingEmail.objects.get().status, "sent")

    def test_smtp_retry_and_backoff(self):
        self.booking()
        with patch("clinic.email_delivery.EmailMultiAlternatives.send", side_effect=ConnectionError("private")):
            self.assertTrue(deliver_one())
        row = BookingEmail.objects.get()
        self.assertEqual((row.status, row.attempts), ("pending", 1))
        self.assertNotIn("private", row.error)
        self.assertGreater(row.due, timezone.now())
        self.assertFalse(deliver_one())
        BookingEmail.objects.update(due=timezone.now())
        self.assertTrue(deliver_one())
        row.refresh_from_db()
        self.assertEqual((row.status, row.attempts), ("sent", 2))
        self.assertIsNotNone(row.sent)

    def test_outbox_rolls_back(self):
        with transaction.atomic():
            self.booking()
            transaction.set_rollback(True)
        self.assertFalse(BookingEmail.objects.exists())
        self.assertFalse(deliver_one())

    def test_reminder_and_cancel_suppression(self):
        v = self.booking()
        for _ in range(2):
            call_command("reminders")
        self.assertEqual(BookingEmail.objects.filter(event="reminder").count(), 1)
        self.assertEqual(self.post(self.user, "Cancel", id=v.pk, version=1), 200)
        while deliver_one():
            pass
        self.assertEqual(BookingEmail.objects.filter(status="skipped").count(), 2)
        self.assertEqual([m.subject for m in mail.outbox], ["Appointment cancelled"])

    def test_report_and_payments(self):
        v = self.booking()
        report = Report.objects.create(visit=v, test="private assay", result="private result", state="Review")
        self.assertEqual(self.post(self.account("reviewer"), "Publish", id=v.pk, report=report.pk, version=1), 200)
        staff = self.account("finance")
        for version, action in enumerate(["Pay", "Refund"], 2):
            self.assertEqual(self.post(staff, action, amount="40", reason="private reason", id=v.pk, version=version), 200)
        while deliver_one():
            pass
        self.assertCountEqual([m.subject for m in mail.outbox],
            ["Appointment confirmed", "A report is available", "Payment confirmed", "Refund confirmed"])
        for msg in mail.outbox:
            self.assertNotIn("private", msg.body.lower().replace("private information", ""))

    def test_concurrent_workers(self):
        self.booking()
        barrier = Barrier(2)
        def attempt(_):
            try:
                barrier.wait(timeout=5)
                return deliver_one()
            finally:
                connections.close_all()
        with ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(pool.map(attempt, range(2)), [True, False])
        self.assertEqual(len(mail.outbox), 1)

    def test_admin_scope_and_retry(self):
        row = enqueue("registration", self.user.pk, account=self.user)
        BookingEmail.objects.update(status="failed", attempts=6, failures=6)
        url = "/admin/clinic/bookingemail/"
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(url).status_code, 302)
        self.user.is_staff = True
        self.user.save()
        self.assertEqual(self.client.get(url).status_code, 403)
        self.user.user_permissions.add(Permission.objects.get(codename="view_bookingemail"))
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        self.assertNotContains(r, self.user.email + "</td>")
        self.assertNotContains(r, "Retry selected failed deliveries")
        self.user.user_permissions.add(Permission.objects.get(codename="retry_bookingemail"))
        self.client.post(url, {"action":"retry_failed", "_selected_action":[row.pk]})
        row.refresh_from_db()
        self.assertEqual((row.status, row.attempts, row.failures), ("pending", 6, 0))

    def test_skips_and_test_command(self):
        for address in ["", "invalid", "demo@medlife.test"]:
            self.user.email = address
            row = enqueue("registration", address, account=self.user)
            self.assertEqual(row.status, "skipped")
        output = StringIO()
        call_command("test_email", "--to", "operator@example.org", "--dry-run", stdout=output)
        self.assertIn("MedLife", output.getvalue())
        self.assertEqual(len(mail.outbox), 0)
        with self.assertRaises(CommandError):
            call_command("test_email", "--to", "operator@example.org", "--send")

    def test_reschedule_and_session_cancel(self):
        original = self.booking()
        target = self.s.slot_set.order_by("start").last()
        self.assertEqual(self.post(self.user, "Reschedule", id=original.pk, version=1, slot=target.pk), 200)
        self.assertCountEqual(BookingEmail.objects.values_list("event", flat=True), ["reschedule", "confirmation"])
        self.assertEqual(self.post(self.d.account, "Close session", id=self.s.pk, reason="Schedule change"), 200)
        while deliver_one():
            pass
        self.assertEqual([m.subject for m in mail.outbox], ["Doctor session cancelled"])

    def test_registration_and_queue(self):
        payload = {"mode":"register", "email":"welcome@example.org", "password":"Fictional-pass-49!",
                   "name":"Example", "phone":"01000000011", "dob":"1999-01-01"}
        from rest_framework.test import APIClient
        client = APIClient(enforce_csrf_checks=True)
        csrf = client.get("/api/home/").json()["csrf"]
        with patch("clinic.api.auth_request", return_value={"user": {"id": "af3b201f-d515-43c6-8a40-d36f491b1e4e"}}):
            self.assertEqual(client.post("/api/auth/", payload, format="json", HTTP_X_CSRFTOKEN=csrf).status_code, 202)
        with patch("clinic.identity.auth_request", side_effect=[{"access_token": "fictional-user-token"}, {"id": "af3b201f-d515-43c6-8a40-d36f491b1e4e", "email": "welcome@example.org", "user_metadata": {"medlife_registration": True, "name": "Example", "phone": "01000000011", "dob": "1999-01-01"}}]):
            self.assertEqual(client.post("/api/auth/", {"mode": "login", "email": payload["email"], "password": payload["password"]}, format="json", HTTP_X_CSRFTOKEN=csrf).status_code, 200)
        self.assertTrue(deliver_one())
        self.assertEqual(mail.outbox[0].to, ["welcome@example.org"])
        from .models import Patient
        from .services import notify_approaching
        for i, slot in enumerate(self.s.slot_set.order_by("start")[:3]):
            patient = self.p[0] if i == 2 else Patient.objects.create(name="Fictional", dob="1999-01-01", phone="01000000011")
            Visit.objects.create(patient=patient, session=self.s, slot=slot, state="Waiting")
            notify_approaching(self.s)
        notify_approaching(self.s)
        self.assertEqual(BookingEmail.objects.filter(event="queue").count(), 1)
        self.assertTrue(deliver_one())
        self.assertEqual(mail.outbox[-1].subject, "Your turn is approaching")
