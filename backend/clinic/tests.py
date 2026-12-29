from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4
from django.db import connections, IntegrityError
from django.test import TransactionTestCase, override_settings
from rest_framework.test import APIClient
from .services import *


class Operations(TransactionTestCase):
    def setUp(self):
        self.b = Branch.objects.create(name="A")
        self.d = Doctor.objects.create(name="Test", account=self.account("doctor"))
        self.s = schedule(self.d, self.b, tz.now() + timedelta(minutes=5), 4, 500)
        self.slot = self.s.slot_set.first()
        self.users = [self.account("patient", str(i)) for i in range(2)]
        self.p = [
            Patient.objects.create(
                account=u, name=u.username, dob="1990-01-01", phone="01000000000"
            )
            for u in self.users
        ]

    def account(self, role, suffix=""):
        return User.objects.create(
            username=role + suffix,
            email=role + suffix + "@demo.test",
            role=role,
            branch=self.b,
        )

    def client_for(self, u):
        c = APIClient()
        c.force_authenticate(user=u)
        return c

    def post(self, u, action, key=None, **kw):
        return (
            self.client_for(u)
            .post(
                "/api/change/",
                dict(action=action, **kw),
                format="json",
                HTTP_IDEMPOTENCY_KEY=str(key or uuid4()),
            )
            .status_code
        )

    def test_race(self):
        barrier = Barrier(2)

        def attempt(u):
            try:
                barrier.wait(timeout=10)
                return self.post(u, "Book", slot=self.slot.pk)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(pool.map(attempt, self.users), [200, 409])
        self.assertEqual(Visit.objects.count(), 1)
        self.assertEqual(Notice.objects.count(), 1)

    def test_retry_and_failed_move(self):
        k = uuid4()
        for _ in range(2):
            self.assertEqual(
                self.post(self.users[0], "Book", k, slot=self.slot.pk), 200
            )
        self.assertEqual(Notice.objects.count(), 1)
        v = Visit.objects.get()
        target = self.s.slot_set.last()
        self.post(self.users[1], "Book", slot=target.pk)
        self.assertEqual(
            self.post(self.users[0], "Reschedule", id=v.pk, version=1, slot=target.pk),
            409,
        )
        v.refresh_from_db()
        self.assertEqual(v.state, "Booked")

    def test_privacy(self):
        self.post(self.users[0], "Book", slot=self.slot.pk)
        v = Visit.objects.get()
        r = Report.objects.create(
            visit=v, test="Test", result="pending demo", state="Review"
        )

        def records(u):
            return self.client_for(u).get("/api/desk/").json()["visits"]

        self.assertEqual(records(self.users[1]), [])
        self.assertEqual(records(self.users[0])[0]["reports"][0]["result"], "")
        self.assertEqual(
            self.post(self.users[0], "Publish", id=v.pk, report=r.pk, version=1), 403
        )
        self.assertEqual(
            self.post(
                self.account("reviewer"), "Publish", id=v.pk, report=r.pk, version=1
            ),
            200,
        )
        self.assertEqual(
            records(self.users[0])[0]["reports"][0]["result"], "pending demo"
        )
        staff = self.account("reception")
        staff.branch = Branch.objects.create(name="B")
        staff.save()
        self.assertEqual(records(staff), [])

    def test_queue(self):
        v = Visit.objects.create(
            patient=self.p[0], slot=self.slot, session=self.s, state="Waiting", serial=1
        )
        for version, action in enumerate(
            ["Call", "Skip", "Recall", "Start", "Complete"], 1
        ):
            self.assertEqual(
                self.post(self.d.account, action, id=v.pk, version=version), 200
            )
        self.assertEqual(self.post(self.d.account, "Complete", id=v.pk, version=5), 409)

    def test_overlap(self):
        with self.assertRaises(IntegrityError):
            schedule(self.d, Branch.objects.create(name="B"), self.slot.start, 1, 100)

    def test_refund(self):
        self.post(self.users[0], "Book", slot=self.slot.pk)
        staff = self.account("finance")
        params = dict(id=Visit.objects.get().pk, reason="demo")
        self.assertEqual(
            self.post(staff, "Pay", amount="300", version=1, **params), 200
        )
        self.assertEqual(
            self.post(staff, "Refund", amount="301", version=2, **params), 400
        )
        self.assertEqual(Entry.objects.count(), 1)

    def test_cancel_session(self):
        self.post(self.users[0], "Book", slot=self.slot.pk)
        self.assertEqual(
            self.post(self.d.account, "Close session", id=self.s.pk, reason="Away"), 200
        )
        self.assertEqual(Visit.objects.get().state, "Cancelled")
        self.assertEqual(self.post(self.users[1], "Book", slot=self.slot.pk), 409)

    def test_csrf(self):
        self.assertEqual(
            APIClient(enforce_csrf_checks=True)
            .post("/api/auth/", {"mode": "logout"})
            .status_code,
            403,
        )

    def test_profile_and_staff_scope(self):
        c = self.client_for(self.users[0])
        self.assertEqual(
            c.post(
                "/api/profile/", {"phone": "01000000089"}, format="json"
            ).status_code,
            200,
        )
        self.assertEqual(c.get("/api/profile/").json()["phone"], "01000000089")
        self.assertNotIn("staff", c.get("/api/desk/").json())
        manager = self.account("manager")
        other = self.account("finance")
        other.branch = Branch.objects.create(name="elsewhere")
        other.save()
        staff = self.client_for(manager).get("/api/desk/").json()["staff"]
        self.assertEqual({x["role"] for x in staff}, {"manager", "doctor"})

    @override_settings(
        DEBUG=True, BOOKING_EMAILS=True, EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_reset_link_single_use(self):
        from django.core import mail
        from urllib.parse import urlsplit, parse_qsl

        user = self.users[0]
        user.email = "reset@example.org"
        user.set_password("Old-Demo-Password!82")
        user.save()
        c = APIClient()
        self.assertEqual(
            c.post("/api/reset/", {"email": user.email}, format="json").status_code, 200
        )
        from .email_delivery import deliver_one
        self.assertTrue(deliver_one())
        url = next(line for line in mail.outbox[0].body.splitlines() if line.startswith("http"))
        data = dict(parse_qsl(urlsplit(url).query))
        data["password"] = "New-Demo-Password!37"
        self.assertEqual(c.post("/api/reset/", data, format="json").status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.check_password(data["password"]))
        self.assertEqual(c.post("/api/reset/", data, format="json").status_code, 400)

    def test_support_is_private_and_scoped(self):
        patient = self.client_for(self.users[0])
        manager = self.client_for(self.account("manager"))
        other = self.account("manager", "Other")
        other.branch = Branch.objects.create(name="Elsewhere")
        other.save()
        payload = {
            "topic": "Appointments",
            "branch": self.b.pk,
            "message": "How to check in?",
        }
        key = str(uuid4())
        for _ in range(2):
            entries = patient.post(
                "/api/support/", payload, format="json", HTTP_IDEMPOTENCY_KEY=key
            ).json()
            self.assertEqual(len(entries), 1)
        self.assertEqual(self.client_for(self.users[1]).get("/api/support/").json(), [])
        reply = {"id": entries[0]["id"], "answer": "Visit reception."}
        self.assertEqual(
            self.client_for(other)
            .post("/api/support/", reply, format="json")
            .status_code,
            403,
        )
        self.assertEqual(
            manager.post("/api/support/", reply, format="json").status_code, 200
        )
        self.assertEqual(
            manager.post("/api/support/", reply, format="json").status_code, 409
        )
        self.assertEqual(
            patient.get("/api/support/").json()[0]["answer"], reply["answer"]
        )
        self.assertTrue(Notice.objects.filter(patient=self.p[0]).exists())

    def future_midnight(self):
        return (tz.localtime() + timedelta(days=3)).replace(hour=0, minute=0, second=0, microsecond=0)

    def test_daily_rule_across_slots_branches_and_states(self):
        start = self.future_midnight()
        session = schedule(self.d, self.b, start, 2, 500)
        branch = Branch.objects.create(name="Other")
        other = schedule(self.d, branch, start + timedelta(hours=1), 1, 500)
        u = self.users[0]
        first, second = session.slot_set.order_by("start")
        self.assertEqual(self.post(u, "Book", slot=first.pk), 200)
        v = Visit.objects.get()
        for state in ["Booked", "Waiting", "Called", "Consulting", "Skipped", "Completed", "Absent"]:
            v.state = state
            v.save()
            for slot in [first, second, other.slot_set.get()]:
                with self.subTest(state=state, slot=slot.pk):
                    r = self.client_for(u).post("/api/change/", {"action": "Book", "slot": slot.pk},
                        format="json", HTTP_IDEMPOTENCY_KEY=str(uuid4()))
                    self.assertEqual(r.status_code, 409)
                    self.assertEqual(r.json()["detail"], "You already have an appointment with this doctor on the selected date.")
        self.assertEqual(self.post(self.users[1], "Book", slot=second.pk), 200)
        self.assertEqual(Notice.objects.count(), 2)

    def test_midnight_and_other_doctors(self):
        midnight = self.future_midnight()
        s = schedule(self.d, self.b, midnight - timedelta(minutes=15), 3, 500)
        before, after, later = s.slot_set.order_by("start")
        u = self.users[0]
        self.assertEqual(self.post(u, "Book", slot=before.pk), 200)
        self.assertEqual(self.post(u, "Book", slot=after.pk), 200)
        self.assertEqual(self.post(u, "Book", slot=later.pk), 409)
        other = Doctor.objects.create(name="Other", account=self.account("doctor", "2"))
        s2 = schedule(other, self.b, midnight, 2, 500)
        first, second = s2.slot_set.order_by("start")
        self.assertEqual(self.post(u, "Book", slot=first.pk), 409)
        self.assertEqual(self.post(u, "Book", slot=second.pk), 200)

    def test_daily_race(self):
        start = self.future_midnight()
        slots = [schedule(self.d, self.b, start + timedelta(hours=i), 1, 500).slot_set.get() for i in range(2)]
        barrier = Barrier(2)
        def attempt(slot):
            try:
                barrier.wait(timeout=10)
                return self.post(self.users[0], "Book", slot=slot.pk)
            finally:
                connections.close_all()
        with ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(pool.map(attempt, slots), [200, 409])
        self.assertEqual(Visit.objects.count(), 1)
        self.assertEqual(Notice.objects.count(), 1)

    def test_daily_reschedule_cancel_and_scoped_availability(self):
        u = self.users[0]
        start = self.future_midnight()
        s = schedule(self.d, self.b, start, 2, 500)
        first, second = s.slot_set.order_by("start")
        self.assertEqual(self.post(u, "Book", slot=first.pk), 200)
        old = Visit.objects.get()
        self.assertEqual(self.post(u, "Reschedule", id=old.pk, version=1, slot=second.pk), 200)
        new = Visit.objects.exclude(state="Cancelled").get()
        self.assertEqual(new.slot, second)
        def bookings(actor):
            return self.client_for(actor).get("/api/home/", {"patient": self.p[0].pk}).json()["bookings"]
        self.assertEqual(bookings(u)[0]["id"], new.pk)
        self.assertEqual(bookings(self.users[1]), [])
        staff = self.account("reception")
        self.assertEqual(bookings(staff)[0]["id"], new.pk)
        staff.branch = Branch.objects.create(name="Different")
        staff.save()
        self.assertEqual(set(bookings(staff)[0]), {"doctor", "day"})
        local_slot = schedule(self.d, staff.branch, start + timedelta(hours=1), 1, 500).slot_set.get()
        self.assertEqual(self.post(staff, "Book", patient=self.p[0].pk, slot=local_slot.pk), 409)
        self.assertEqual(self.post(u, "Cancel", id=new.pk, version=1), 200)
        self.assertEqual(bookings(u), [])
        self.assertEqual(self.post(u, "Book", slot=first.pk), 200)
