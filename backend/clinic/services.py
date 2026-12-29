from datetime import timedelta, date, datetime
import re
from django.db import transaction
from django.db.models import Max
from django.utils import timezone as tz
from rest_framework.exceptions import ValidationError, PermissionDenied, APIException
from .models import *
from .email_delivery import enqueue


class Conflict(APIException):
    status_code = 409
    default_detail = "Availability changed. Check the latest details and try again."


def require(condition):
    if not condition:
        raise PermissionDenied()


def check(condition, message="Invalid request"):
    if not condition:
        raise ValidationError({"detail": message})


def clean(d, key, limit=100):
    value = d.get(key, "")
    check(isinstance(value, str) and 0 < len(value.strip()) <= limit, f"Check {key}.")
    return value.strip()


def patient_details(d):
    dob = date.fromisoformat(clean(d, "dob"))
    phone = clean(d, "phone", 20)
    check(
        dob <= tz.localdate() and re.fullmatch(r"\+?\d{7,15}", phone),
        "Check phone number and birth date.",
    )
    return dict(name=clean(d, "name"), phone=phone, dob=dob)


def visible(u):
    qs = Visit.objects.select_related(
        "patient", "slot", "session__doctor", "session__branch"
    )
    if u.role == "patient":
        return qs.filter(patient__account=u)
    if u.role == "doctor":
        return qs.filter(session__doctor__account=u)
    return qs.filter(session__branch=u.branch)


@transaction.atomic
def schedule(doctor, branch, start, count, fee):
    check(1 <= count <= 32 and 0 <= fee <= 100000)
    check(doctor.is_active, "This doctor is inactive.")
    s = Session.objects.create(
        doctor=doctor,
        branch=branch,
        period=(start, start + timedelta(minutes=count * 15)),
        fee=fee,
    )
    Slot.objects.bulk_create(
        [Slot(session=s, start=start + timedelta(minutes=i * 15)) for i in range(count)]
    )
    return s


def record(u, action, obj, branch=None, reason=""):
    Audit.objects.create(
        actor=u,
        action=action,
        target=f"{obj._meta.model_name} {obj.pk}",
        branch=branch,
        reason=reason,
    )


def notify(v, text):
    Notice.objects.create(
        patient=v.patient,
        message=f"{v.session.branch.name} · {v.session.doctor.name} · {text}",
    )


def lock_sessions(ids):
    return {
        s.pk: s
        for s in Session.objects.select_for_update().filter(pk__in=ids).order_by("pk")
    }


@transaction.atomic
def book(u, d, old=None):
    require(u.role in ["patient", "reception"])
    slot = Slot.objects.get(id=int(d["slot"]))
    # Serialize bookings while allowing concurrent notices to reference the patient.
    patients = Patient.objects.select_for_update(no_key=True)
    if old:
        patient = patients.get(pk=old.patient_id)
    elif u.role == "patient":
        patient = patients.get(account=u)
    else:
        patient = patients.get(pk=int(d["patient"]))
    sessions = lock_sessions([slot.session_id] + ([old.session_id] if old else []))
    s = sessions[slot.session_id]
    require(u.role == "patient" or s.branch_id == u.branch_id)
    if s.doctor.supabase_id:
        from .directory_api import assignment, mapped_branch, one
        remote = one("doctors", s.doctor.supabase_id)
        assigned = assignment(s.doctor.supabase_id, mapped_branch(s.branch.name))
        check(remote["is_active"] and assigned["is_active"], "This doctor is no longer available at this branch.")
    if s.cancelled or slot.start <= tz.now():
        raise Conflict()
    if old:
        require(old.session.doctor_id == s.doctor_id)
        cancel(u, d, old, "Rescheduled")
    active = Visit.objects.filter(patient=patient).exclude(state="Cancelled")
    if active.filter(session__doctor_id=s.doctor_id, slot__start__date=tz.localdate(slot.start)).exists():
        raise Conflict("You already have an appointment with this doctor on the selected date.")
    if (
        Visit.objects.filter(
            patient=patient,
            slot__start__gt=slot.start - timedelta(minutes=15),
            slot__start__lt=slot.start + timedelta(minutes=15),
        )
        .exclude(state="Cancelled")
        .exists()
    ):
        raise Conflict()
    v = Visit.objects.create(patient=patient, slot=slot, session=s)
    enqueue("reschedule" if old else "confirmation", v.pk, visit=v)
    record(u, "Book", v, s.branch)
    notify(v, "Booked for " + tz.localtime(slot.start).strftime("%d %b %H:%M"))


def current(d, old):
    v = Visit.objects.select_for_update().get(pk=old.pk)
    if v.version != d.get("version"):
        raise Conflict()
    return v


def cancel(u, d, old, reason):
    require(u.role in ["patient", "reception"])
    v = current(d, old)
    check(
        v.state == "Booked" and not v.entry_set.exists(),
        "Only unpaid bookings can be cancelled. Contact the desk.",
    )
    v.state = "Cancelled"
    v.version += 1
    v.save()
    if reason == "Cancelled":
        enqueue("cancellation", v.pk, visit=v)
    notify(v, reason)
    record(u, "Cancel", v, v.session.branch, reason)


TRANSITIONS = {
    "Check in": ("Booked", "Waiting", "reception"),
    "Call": ("Waiting", "Called", "doctor"),
    "Start": ("Called", "Consulting", "doctor"),
    "Skip": ("Called", "Skipped", "doctor"),
    "Recall": ("Skipped", "Called", "doctor"),
    "Complete": ("Consulting", "Completed", "doctor"),
    "No show": ("Booked", "Absent", "reception"),
}


def change(u, d):
    a = clean(d, "action")
    if a == "Book":
        return book(u, d)
    if a == "Register":
        require(u.role == "reception")
        data = patient_details(d)
        check(
            not Patient.objects.filter(**data).exists(),
            "Matching profile exists. Search by phone.",
        )
        patient = Patient.objects.create(**data)
        record(u, a, patient, u.branch)
        enqueue("registration", f"intake-{patient.pk}")
        return
    if a == "Schedule":
        require(u.role == "manager")
        start = tz.make_aware(datetime.fromisoformat(clean(d, "start")))
        check(
            start > tz.now()
            and start.minute % 15 == 0
            and not start.second
            and not start.microsecond,
            "Choose a future quarter hour.",
        )
        doctor = Doctor.objects.get(pk=int(d["doctor"]))
        fee = int(d["fee"])
        if doctor.supabase_id:
            from .directory_api import assignment, mapped_branch, one
            remote = one("doctors", doctor.supabase_id)
            assigned = assignment(doctor.supabase_id, mapped_branch(u.branch.name))
            check(remote["is_active"] and assigned["is_active"], "This doctor is no longer available at this branch.")
            fee = int(assigned["consultation_fee"])
            DirectoryAssignment.objects.update_or_create(doctor=doctor, branch=u.branch, defaults={"fee": fee, "is_active": True})
        s = schedule(
            doctor,
            u.branch,
            start,
            int(d["count"]),
            fee,
        )
        record(u, a, s, u.branch)
        return
    if a == "Close session":
        require(u.role in ["manager", "doctor"])
        s = Session.objects.select_for_update().get(pk=int(d["id"]))
        require(
            s.doctor.account_id == u.pk
            if u.role == "doctor"
            else s.branch_id == u.branch_id
        )
        reason = clean(d, "reason")
        check(
            not s.cancelled and not s.visit_set.filter(state="Consulting").exists(),
            "Finish current consultation first.",
        )
        s.cancelled = True
        s.save()
        for v in s.visit_set.exclude(state__in=["Completed", "Cancelled", "Absent"]):
            v.state = "Cancelled"
            v.version += 1
            v.save()
            enqueue("session_cancel", v.pk, visit=v)
            notify(v, "Session cancelled. " + reason)
        record(u, a, s, s.branch, reason)
        return
    old = visible(u).get(pk=int(d["id"]))
    if a == "Reschedule":
        return book(u, d, old)
    lock_sessions([old.session_id])
    if a == "Cancel":
        return cancel(u, d, old, "Cancelled")
    v = current(d, old)
    s = v.session
    reason = ""
    if a in TRANSITIONS:
        before, after, role = TRANSITIONS[a]
        require(u.role == role)
        check(v.state == before and not s.cancelled)
        if a == "Check in":
            check(
                tz.localdate(v.slot.start) == tz.localdate(),
                "Check in on the appointment date.",
            )
            v.serial = (s.visit_set.aggregate(n=Max("serial"))["n"] or 0) + 1
        if a == "No show":
            check(tz.now() > v.slot.start, "Appointment has not started yet.")
        if a == "Call":
            check(
                s.visit_set.filter(state="Waiting").order_by("slot__start").first()
                == v,
                "Call the first waiting patient.",
            )
        v.state = after
        notify(v, after)
    elif a == "Order test":
        require(u.role == "doctor")
        check(v.state in ["Consulting", "Completed"])
        Report.objects.create(visit=v, test=clean(d, "test", 80))
        notify(v, "Test ordered")
    elif a in ["Collect", "Submit", "Return", "Publish"]:
        r = v.report_set.get(pk=int(d["report"]))
        require(u.role == ("lab" if a in ["Collect", "Submit"] else "reviewer"))
        before, after = {
            "Collect": ("Ordered", "Processing"),
            "Submit": ("Processing", "Review"),
            "Return": ("Review", "Processing"),
            "Publish": ("Review", "Published"),
        }[a]
        check(r.state == before)
        if a == "Submit":
            r.result = clean(d, "result", 2000)
            r.prepared = u
        if a == "Publish":
            require(r.prepared_id != u.pk)
        r.state = after
        r.save()
        if a == "Publish":
            enqueue("publication", r.pk, visit=v)
        notify(v, "Report " + after.lower())
    elif a in ["Pay", "Refund", "Discount"]:
        require(u.role == "finance")
        amount = int(clean(d, "amount", 7))
        reason = clean(d, "reason")
        paid, fee = balance(v)
        check(
            0 < amount <= (paid if a == "Refund" else fee - paid),
            "Amount exceeds available balance.",
        )
        entry = Entry.objects.create(
            actor=u,
            visit=v,
            reason=reason,
            amount=-amount if a == "Refund" else amount,
            kind=a,
        )
        if a in ("Pay", "Refund"):
            enqueue("payment" if a == "Pay" else "refund", entry.pk, visit=v)
        notify(v, f"{a} · ৳{amount}")
    else:
        raise ValidationError()
    v.version += 1
    v.save()
    if a in TRANSITIONS:
        notify_approaching(s)
    record(u, a, v, s.branch, reason)


def notify_approaching(session):
    waiting = session.visit_set.filter(state="Waiting").order_by("slot__start")
    for approaching in waiting[2:3]:
        enqueue("queue", approaching.pk, visit=approaching)


def balance(v):
    entries = list(v.entry_set.all())
    paid = sum(e.amount for e in entries if e.kind != "Discount")
    fee = (
        0
        if v.state == "Cancelled"
        else v.session.fee - sum(e.amount for e in entries if e.kind == "Discount")
    )
    return paid, fee
