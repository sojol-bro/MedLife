"""Transactional email outbox. SMTP runs only in a worker or an explicit test send."""
from datetime import timedelta
from smtplib import SMTPException, SMTPResponseException
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.core.mail import EmailMultiAlternatives
from django.core.validators import validate_email
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone

from .models import BookingEmail


# Subject, authenticated portal route and button label.
EVENTS = {
    "registration": ("Welcome to MedLife", "Overview", "Open patient portal"),
    "confirmation": ("Appointment confirmed", "Appointments", "View Appointment"),
    "cancellation": ("Appointment cancelled", "Appointments", "View appointments"),
    "reschedule": ("Appointment rescheduled", "Appointments", "View Appointment"),
    "session_cancel": ("Doctor session cancelled", "Appointments", "View appointments"),
    "reminder": ("Appointment reminder", "Appointments", "View Appointment"),
    "queue": ("Your turn is approaching", "Queue", "View queue"),
    "publication": ("A report is available", "Reports", "Open secure portal"),
    "payment": ("Payment confirmed", "Bills", "View statement"),
    "refund": ("Refund confirmed", "Bills", "View statement"),
    "reset": ("Reset your MedLife password", "Reset", "Reset password"),
    "test": ("MedLife email delivery test", "Sign-in", "Open MedLife"),
}


def recipient_issue(address):
    try:
        validate_email(address)
    except ValidationError:
        return "Missing or invalid recipient"
    if address.rsplit("@", 1)[1].lower().endswith(".test"):
        return "Fictional recipient"
    return ""


def config_issue():
    url = urlsplit(settings.FRONTEND_URL)
    if url.scheme not in ("http", "https") or not url.hostname or url.username or url.password or url.fragment or url.query:
        return "Invalid portal URL"
    if settings.EMAIL_BACKEND.endswith("smtp.EmailBackend"):
        if settings.EMAIL_HOST != "smtp.gmail.com" or settings.EMAIL_PORT != 587 or not settings.EMAIL_USE_TLS:
            return "Gmail requires STARTTLS on port 587"
        if recipient_issue(settings.EMAIL_HOST_USER) or not settings.EMAIL_HOST_PASSWORD:
            return "Gmail sender or App Password missing"
    return ""


def enqueue(event, ident, *, visit=None, account=None, token=""):
    if visit:
        account = visit.patient.account
    address = account.email if account else ""
    issue = recipient_issue(address) or ("" if settings.BOOKING_EMAILS else "Delivery disabled")
    return BookingEmail.objects.get_or_create(
        key=f"{event}:{ident}",
        defaults=dict(event=event, visit=visit, account=account, recipient=address,
                      token="" if issue else token, status="skipped" if issue else "pending",
                      error=issue, due=timezone.now()),
    )[0]


def obsolete(row):
    user = row.account
    if not user or not user.is_active or user.email != row.recipient:
        return "Recipient changed or inactive"
    v = row.visit
    if v and v.patient.account_id != user.pk:
        return "Recipient changed"
    if row.event in ("confirmation", "reschedule", "reminder") and (
        v.state != "Booked" or v.slot.start <= timezone.now()
    ):
        return "Appointment no longer upcoming"
    if row.event == "queue":
        if v.state != "Waiting" or v.session.visit_set.filter(
            state="Waiting", slot__start__lt=v.slot.start
        ).count() > 2:
            return "Queue position changed"
    if row.event == "reset" and not default_token_generator.check_token(user, row.token):
        return "Reset request expired"
    return recipient_issue(row.recipient)


def message(event, recipient, *, name="Patient", visit=None, reset_query="", delivery_id=None):
    title, route, button = EVENTS[event]
    url = f"{settings.FRONTEND_URL.rstrip('/')}/{reset_query}#/{route}"
    context = dict(name=name or "Patient", title=title, url=url, button=button)
    if visit:
        context.update(reference=visit.pk, branch=visit.session.branch.name,
                       appointment=timezone.localtime(visit.slot.start).strftime("%d %B %Y, %I:%M %p (Dhaka)"))
    context["body"] = render_to_string(f"clinic/email/{event}.txt", context).strip()
    plain = render_to_string("clinic/email/base.txt", context)
    headers = {}
    if delivery_id:
        domain = settings.DEFAULT_FROM_EMAIL.split("@")[-1]
        headers["Message-ID"] = f"<medlife.delivery.{delivery_id}@{domain}>"
    msg = EmailMultiAlternatives(title, plain, settings.DEFAULT_FROM_EMAIL, [recipient], headers=headers)
    msg.attach_alternative(render_to_string("clinic/email/base.html", context), "text/html")
    return msg


@transaction.atomic
def deliver_one():
    if not settings.BOOKING_EMAILS:
        return False
    row = (BookingEmail.objects.select_for_update(skip_locked=True)
           .filter(status="pending", due__lte=timezone.now()).order_by("due", "pk").first())
    if not row:
        return False
    issue = obsolete(row)
    if issue:
        row.status, row.error = "skipped", issue
    else:
        row.attempts += 1
        try:
            issue = config_issue()
            if issue:
                raise ValueError(issue)
            query = f"?uid={row.account_id}&token={row.token}" if row.event == "reset" else ""
            msg = message(row.event, row.recipient, name=row.account.first_name, visit=row.visit,
                          reset_query=query, delivery_id=row.pk)
            if msg.send() != 1:
                raise SMTPException()
        except (OSError, SMTPException, ValueError) as exc:
            row.failures += 1
            permanent = isinstance(exc, ValueError) or isinstance(exc, SMTPResponseException) and exc.smtp_code >= 500
            row.status = "failed" if permanent or row.failures >= 6 else "pending"
            row.error = issue or (f"SMTP {exc.smtp_code}" if isinstance(exc, SMTPResponseException) else "SMTP delivery unavailable")
            row.due = timezone.now() + timedelta(seconds=30 * 2 ** (row.failures - 1))
        else:
            row.status, row.sent, row.error = "sent", timezone.now(), ""
    if row.status in ("sent", "skipped"):
        row.token = ""
    row.save()
    return True
