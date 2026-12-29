import hashlib, json
from uuid import UUID
from django.contrib.auth import login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.validators import validate_email
from django.core.exceptions import ValidationError as Invalid, ObjectDoesNotExist
from django.db import IntegrityError, DataError
from django.db.models import Exists, OuterRef, Q
from django.middleware.csrf import get_token
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.cache import never_cache
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.throttling import AnonRateThrottle
from rest_framework.response import Response
from .services import *
from django.conf import settings
from .identity import demo_login, verified_account, mark_session
from .supabase_gateway import auth_request


class LoginLimit(AnonRateThrottle):
    rate = "25/min"


def identity(u):
    if u.is_authenticated:
        return dict(
            name=u.first_name or u.username,
            role=u.role,
            branch=u.branch_id,
            admin=u.is_staff,
            cms=u.is_superuser and settings.CMS_ENABLED,
        )


@never_cache
@api_view(["GET"])
@permission_classes([])
def home(request):
    slots = (
        Slot.objects.filter(session__cancelled=False, start__gt=tz.now())
        .annotate(directory_active=Exists(DirectoryAssignment.objects.filter(
            doctor_id=OuterRef("session__doctor_id"), branch_id=OuterRef("session__branch_id"), is_active=True,
        )))
        .filter(Q(session__doctor__supabase_id__isnull=True) | Q(directory_active=True))
        .exclude(
            visit__state__in=[
                "Booked",
                "Waiting",
                "Called",
                "Skipped",
                "Consulting",
                "Completed",
                "Absent",
            ]
        )
        .order_by("start")
    )
    bookings = []
    u = request.user
    patient_filter = None
    if u.is_authenticated and u.role == "patient":
        patient_filter = {"patient__account": u}
    elif request.query_params.get("patient"):
        require(u.is_authenticated and u.role == "reception")
        check(request.query_params["patient"].isdecimal())
        patient_filter = {"patient_id": request.query_params["patient"]}
    if patient_filter:
        visits = Visit.objects.filter(**patient_filter, slot__start__date__gte=tz.localdate()).exclude(state="Cancelled")
        overlapping = Visit.objects.filter(
            **patient_filter,
            slot__start__gt=OuterRef("start") - timedelta(minutes=15),
            slot__start__lt=OuterRef("start") + timedelta(minutes=15),
        ).exclude(state="Cancelled").exclude(session__doctor_id=OuterRef("session__doctor_id"))
        slots = slots.filter(~Exists(overlapping))
        for v in visits.select_related("session", "slot").order_by("slot__start"):
            item = dict(doctor=v.session.doctor_id, day=tz.localdate(v.slot.start).isoformat())
            if u.role == "patient" or v.session.branch_id == u.branch_id:
                item.update(id=v.pk, start=v.slot.start, branch=v.session.branch_id, state=v.state)
            bookings.append(item)
    return Response(
        dict(
            bookings=bookings,
            csrf=get_token(request),
            user=identity(request.user),
            branches=Branch.objects.values(),
            doctors=Doctor.objects.filter(is_active=True).values("id", "name", "specialty", "portrait"),
            slots=[
                dict(
                    id=x.pk,
                    doctor=x.session.doctor_id,
                    branch=x.session.branch_id,
                    start=x.start,
                    fee=x.session.fee,
                )
                for x in slots.select_related("session")[:1500]
            ],
        )
    )


@csrf_protect
@api_view(["POST"])
@permission_classes([])
@throttle_classes([LoginLimit])
def auth(request):
    from rest_framework.authentication import SessionAuthentication

    SessionAuthentication().enforce_csrf(request)
    d = request.data
    check(isinstance(d, dict))
    if d.get("mode") == "logout":
        logout(request)
        return Response({})
    email = clean(d, "email", 150).lower()
    password = d.get("password")
    check(isinstance(password, str) and len(password) <= 256)
    try:
        validate_email(email)
        if d.get("mode") == "register":
            with transaction.atomic():
                details = patient_details(d)
                validate_password(password)
                if settings.DEBUG and email.endswith("@medlife.test"):
                    u = User.objects.create_user(email, email, password, first_name=details["name"])
                else:
                    auth_request("signup", "POST", {"email": email, "password": password, "data": {**details, "dob": details["dob"].isoformat(), "medlife_registration": True}})
                    return Response({"detail": "Check your email, then sign in to finish registration."}, status=202)
                Patient.objects.create(account=u, **details)
                enqueue("registration", u.pk, account=u)
                record(u, "Sign up", u)
        else:
            u = demo_login(request, email, password)
            if u is None:
                if settings.DEBUG and email.endswith("@medlife.test"):
                    return Response({"detail": "Incorrect email or password."}, status=403)
                u = verified_account(email, password)
            check(u, "Incorrect email or password.")
    except (ValueError, IntegrityError, Invalid):
        return Response(
            {
                "detail": "Check email, date and password strength, or sign in to your existing account."
            },
            status=400,
        )
    login(request, u)
    mark_session(request, u)
    return Response(identity(u))


@never_cache
@api_view(["GET"])
def lookup(request):
    require(request.user.role == "reception")
    phone = clean(request.query_params, "phone", 20)
    require(len(phone) >= 7)
    record(request.user, "Patient lookup", request.user, request.user.branch)
    return Response(
        Patient.objects.filter(phone=phone).values("id", "name", "dob")[:20]
    )


@api_view(["POST"])
def update(request):
    try:
        with transaction.atomic():
            d = request.data
            check(isinstance(d, dict))
            digest = hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()
            key, new = RequestKey.objects.get_or_create(
                actor=request.user,
                key=UUID(request.headers["Idempotency-Key"]),
                defaults={"payload": digest},
            )
            if new:
                change(request.user, d)
            elif key.payload != digest:
                raise Conflict()
        return Response({"ok": True})
    except IntegrityError:
        raise Conflict()
    except (
        KeyError,
        ValueError,
        TypeError,
        Invalid,
        DataError,
        ObjectDoesNotExist,
        OverflowError,
    ):
        return Response(
            {"detail": "Invalid details or unavailable record."}, status=400
        )


@never_cache
@api_view(["GET"])
def desk(request):
    u = request.user
    result = dict(visits=[], sessions=[], notices=[], audit=[])
    qs = visible(u).prefetch_related("report_set", "entry_set").order_by("-slot__start")
    if u.role == "patient":
        result["notices"] = (
            Notice.objects.filter(patient__account=u)
            .order_by("-id")
            .values("message", "created")[:30]
        )
    if u.role in ["lab", "reviewer"]:
        qs = qs.filter(report__isnull=False).distinct()
    if u.role == "manager":
        result["staff"] = list(
            User.objects.filter(branch=u.branch, branch__isnull=False)
            .exclude(role="patient")
            .values("first_name", "role", "is_active")
            .order_by("role")
        )
        result["audit"] = (
            Audit.objects.filter(branch=u.branch)
            .order_by("-pk")
            .values("actor__first_name", "action", "target", "created", "reason")[:40]
        )
    if u.role in ["doctor", "manager"]:
        ss = Session.objects.filter(cancelled=False, period__endswith__gt=tz.now())
        ss = (
            ss.filter(doctor__account=u)
            if u.role == "doctor"
            else ss.filter(branch=u.branch)
        )
        result["sessions"] = [
            dict(
                id=s.pk,
                doctor=s.doctor.name,
                start=s.period.lower,
                branch=s.branch.name,
            )
            for s in ss.select_related("doctor", "branch")
        ]
    rows = list(qs[:250])
    queue = {}
    for session, serial, state in (
        Visit.objects.filter(
            session_id__in={v.session_id for v in rows},
            state__in=["Called", "Consulting", "Waiting"],
        )
        .order_by("slot__start")
        .values_list("session_id", "serial", "state")
    ):
        q = queue.setdefault(session, dict(now=None, line=[]))
        if state == "Waiting":
            q["line"].append(serial)
        else:
            q["now"] = serial
    for v in rows:
        q = queue.get(v.session_id, dict(now=None, line=[]))
        ahead = (
            q["line"].index(v.serial)
            if v.state == "Waiting" and v.serial in q["line"]
            else None
        )
        item = dict(
            id=v.pk,
            version=v.version,
            patient=v.patient.name,
            code=v.patient_id,
            doctor=v.session.doctor.name,
            doctor_id=v.session.doctor_id,
            branch=v.session.branch.name,
            start=v.slot.start,
            state=v.state,
            serial=v.serial,
            now=q["now"],
            ahead=ahead,
            reports=[],
        )
        if u.role in ["patient", "finance", "manager"]:
            item["paid"], item["fee"] = balance(v)
            item["entries"] = [
                dict(kind=e.kind, amount=e.amount, date=e.created)
                for e in v.entry_set.all()
            ]
        if u.role in ["doctor", "patient", "lab", "reviewer"]:
            item["reports"] = [
                dict(
                    id=r.pk,
                    test=r.test,
                    state=r.state,
                    result=(
                        r.result
                        if r.state == "Published" or u.role in ["lab", "reviewer"]
                        else ""
                    ),
                )
                for r in v.report_set.all()
            ]
        result["visits"].append(item)
    return Response(result)
