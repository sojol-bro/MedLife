from django.db import models as m
from django.db.models import Q
from django.contrib.auth.models import AbstractUser
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField


def link(model, **kw):
    return m.ForeignKey(model, on_delete=m.PROTECT, **kw)


class Branch(m.Model):
    name = m.CharField(max_length=80, unique=True)
    address = m.CharField(max_length=150)

    def __str__(self):
        return self.name


class User(AbstractUser):
    email = m.EmailField(unique=True)
    supabase_id = m.UUIDField(unique=True, null=True, blank=True)
    branch = link(Branch, null=True, blank=True)
    role = m.CharField(
        max_length=20,
        default="patient",
        choices=[
            (r, r.title())
            for r in "patient reception doctor lab reviewer finance manager".split()
        ],
    )


class Patient(m.Model):
    account = m.OneToOneField(User, null=True, blank=True, on_delete=m.PROTECT)
    name = m.CharField(max_length=100)
    phone = m.CharField(max_length=20, db_index=True)
    dob = m.DateField()

    def __str__(self):
        return f"ML-{self.pk} {self.name}"


class Doctor(m.Model):
    account = m.OneToOneField(User, on_delete=m.PROTECT)
    supabase_id = m.BigIntegerField(unique=True, null=True, blank=True)
    is_active = m.BooleanField(default=True)
    name = m.CharField(max_length=90)
    specialty = m.CharField(max_length=80)
    portrait = m.PositiveSmallIntegerField(default=0)

    def __str__(self):
        return self.name


class DirectoryAssignment(m.Model):
    doctor = link(Doctor)
    branch = link(Branch)
    fee = m.PositiveIntegerField(default=0)
    is_active = m.BooleanField(default=True)

    class Meta:
        unique_together = [("doctor", "branch")]


class Session(m.Model):
    doctor = link(Doctor)
    branch = link(Branch)
    period = DateTimeRangeField()
    fee = m.PositiveIntegerField()
    cancelled = m.BooleanField(default=False)

    class Meta:
        constraints = [
            ExclusionConstraint(
                name="one_doctor_at_a_time",
                expressions=[("doctor", "="), ("period", "&&")],
                condition=Q(cancelled=False),
            )
        ]


class Slot(m.Model):
    session = link(Session)
    start = m.DateTimeField(db_index=True)

    class Meta:
        unique_together = [("session", "start")]


class Visit(m.Model):
    patient = link(Patient)
    slot = link(Slot)
    session = link(Session)
    state = m.CharField(max_length=16, default="Booked")
    serial = m.PositiveIntegerField(null=True)
    version = m.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            m.UniqueConstraint(
                fields=["slot"], condition=~Q(state="Cancelled"), name="one_booking"
            ),
            m.UniqueConstraint(fields=["session", "serial"], name="one_serial"),
            m.UniqueConstraint(
                fields=["session"],
                condition=Q(state__in=["Called", "Consulting"]),
                name="one_consultation",
            ),
        ]


class Report(m.Model):
    visit = link(Visit)
    test = m.CharField(max_length=80)
    state = m.CharField(max_length=20, default="Ordered")
    result = m.TextField(blank=True)
    prepared = link(User, null=True)


class Entry(m.Model):
    kind = m.CharField(max_length=12)
    visit = link(Visit)
    amount = m.IntegerField()
    reason = m.CharField(max_length=140)
    actor = link(User)
    created = m.DateTimeField(auto_now_add=True)


class Notice(m.Model):
    patient = link(Patient)
    message = m.CharField(max_length=250)
    created = m.DateTimeField(auto_now_add=True)
    key = m.CharField(max_length=120, unique=True, null=True)


class Audit(m.Model):
    actor = link(User)
    branch = link(Branch, null=True)
    action = m.CharField(max_length=60)
    target = m.CharField(max_length=90)
    reason = m.CharField(max_length=140, blank=True)
    created = m.DateTimeField(auto_now_add=True)


class RequestKey(m.Model):
    actor = link(User)
    key = m.UUIDField()
    payload = m.JSONField()

    class Meta:
        unique_together = [("actor", "key")]


class SupportRequest(m.Model):
    owner = link(User, related_name="questions")
    branch = link(Branch)
    topic = m.CharField(max_length=48)
    message = m.CharField(max_length=1000)
    answer = m.CharField(max_length=1000, blank=True)
    created = m.DateTimeField(auto_now_add=True)
    answered = m.DateTimeField(null=True)
    request_id = m.UUIDField(unique=True)


class BookingEmail(m.Model):
    key = m.CharField(max_length=150, unique=True)
    event = m.CharField(max_length=32)
    account = link(User, null=True)
    visit = link(Visit, null=True)
    recipient = m.EmailField(blank=True)
    token = m.CharField(max_length=150, blank=True)
    status = m.CharField(max_length=10, default="pending")
    created = m.DateTimeField(auto_now_add=True)
    due = m.DateTimeField()
    attempts = m.PositiveIntegerField(default=0)
    failures = m.PositiveIntegerField(default=0)
    sent = m.DateTimeField(null=True)
    error = m.CharField(max_length=100, blank=True)

    class Meta:
        indexes = [m.Index(fields=["status", "due"], name="clinic_email_due")]
        permissions = [("retry_bookingemail", "Can retry failed email deliveries")]

    def __str__(self):
        return f"Delivery #{self.pk} ({self.event})"
