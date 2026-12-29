from django.contrib.auth.tokens import default_token_generator
from django.contrib.auth.password_validation import validate_password
from django.views.decorators.cache import never_cache
from django.core.exceptions import ValidationError
from django.conf import settings
from hashlib import sha256
from rest_framework.throttling import SimpleRateThrottle
from .email_delivery import enqueue
from django.db import transaction
from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.response import Response
from .services import check, clean, record, User, Patient
import re


class ResetLimit(SimpleRateThrottle):
    scope = "password_reset"
    rate = "10/min"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}



@api_view(["POST"])
@permission_classes([])
@throttle_classes([ResetLimit])
@transaction.atomic
def reset(request):
    SessionAuthentication().enforce_csrf(request)
    if not settings.DEBUG:
        return Response({"detail": "Password recovery for Supabase Auth accounts is not configured in this app."}, status=503)
    data = request.data
    if data.get("uid"):
        with transaction.atomic():
            uid = str(data["uid"])
            check(uid.isdecimal() and len(uid) <= 18)
            user = (
                User.objects.select_for_update().filter(pk=uid, is_active=True).first()
            )
            check(
                user
                and default_token_generator.check_token(
                    user, clean(data, "token", 150)
                ),
                "Invalid or expired reset link.",
            )
            password = data.get("password")
            check(
                isinstance(password, str) and 8 <= len(password) <= 256,
                "Enter at least 8 characters.",
            )
            try:
                validate_password(password, user)
            except ValidationError as e:
                return Response({"detail": " ".join(e.messages)}, status=400)
            user.set_password(password)
            user.save(update_fields=["password"])
            record(user, "Reset password", user, user.branch)
    else:
        user = User.objects.filter(
            email=clean(data, "email", 150).lower(), is_active=True
        ).first()
        if user and user.has_usable_password():
            token = default_token_generator.make_token(user)
            digest = sha256(token.encode()).hexdigest()
            enqueue("reset", f"{user.pk}:{digest}", account=user, token=token)
    return Response({"ok": True})


@never_cache
@api_view(["GET", "POST"])
@transaction.atomic
def profile(request):
    user = request.user
    patient = Patient.objects.filter(account=user).first()
    if request.method == "POST":
        if patient:
            phone = clean(request.data, "phone", 20)
            check(re.fullmatch(r"\+?\d{7,15}", phone), "Check phone number.")
            patient.phone = phone
            patient.save(update_fields=["phone"])
            record(user, "Update contact", patient)
    return Response(
        dict(
            name=patient.name if patient else user.first_name,
            email=user.email,
            code=patient.pk if patient else None,
            phone=patient.phone if patient else None,
            dob=patient.dob if patient else None,
        )
    )


from .models import SupportRequest, Branch, Notice
from .services import require, Conflict
from django.utils import timezone
from uuid import UUID


@never_cache
@api_view(["GET", "POST"])
@transaction.atomic
def support(request):
    user = request.user
    require(user.role in ["patient", "manager"])
    tickets = (
        SupportRequest.objects.filter(owner=user)
        if user.role == "patient"
        else SupportRequest.objects.filter(branch=user.branch)
    )
    if request.method == "POST":
        data = request.data
        check(isinstance(data, dict))
        if user.role == "patient":
            require(Patient.objects.filter(account=user).exists())
            branch_id = str(data.get("branch", ""))
            check(branch_id.isdecimal() and len(branch_id) <= 18, "Choose a branch.")
            branch = Branch.objects.filter(pk=branch_id).first()
            check(branch, "Choose a branch.")
            topic = clean(data, "topic", 48)
            check(topic in ["Appointments", "Billing", "Diagnostics", "General"])
            try:
                request_id = UUID(request.headers.get("Idempotency-Key", ""))
            except ValueError:
                check(False)
            ticket, new = SupportRequest.objects.get_or_create(
                request_id=request_id,
                defaults=dict(
                    branch=branch,
                    owner=user,
                    topic=topic,
                    message=clean(data, "message", 1000),
                ),
            )
            require(ticket.owner_id == user.id)
            if not new and (
                ticket.branch != branch
                or ticket.message != data["message"].strip()
                or ticket.topic != topic
            ):
                raise Conflict()
            if new:
                record(user, "Open request", ticket, branch)
        else:
            check(type(data.get("id")) is int and 0 < data["id"] < 2**63)
            ticket = tickets.select_for_update().filter(pk=data["id"]).first()
            require(ticket)
            if ticket.answered:
                raise Conflict()
            ticket.answer = clean(data, "answer", 1000)
            ticket.answered = timezone.now()
            ticket.save()
            record(user, "Answer request", ticket, user.branch)
            Notice.objects.create(
                patient=Patient.objects.get(account=ticket.owner),
                message=f"Your branch replied to request #{ticket.pk}. Open Support to read it.",
            )
    return Response(
        list(
            tickets.order_by("-created").values(
                "id",
                "branch__name",
                "topic",
                "message",
                "answer",
                "created",
                "answered",
            )
        )
    )
