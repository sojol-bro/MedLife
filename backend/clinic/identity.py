"""Verify Supabase Auth identity before creating a local Django session."""
from uuid import UUID

from django.conf import settings
from django.contrib.auth import authenticate
from rest_framework.exceptions import PermissionDenied, ValidationError

from .models import User, Patient
from .supabase_gateway import auth_request


def demo_login(request, email, password):
    if not (settings.DEBUG and email.endswith("@medlife.test")):
        return None
    username = User.objects.filter(email__iexact=email).values_list("username", flat=True).first()
    return authenticate(request, username=username or email, password=password)


def verified_session(request):
    user = request.user
    if not user.is_authenticated or not user.is_active:
        return False
    if settings.DEBUG and user.email.lower().endswith("@medlife.test") and request.session.get("demo_verified"):
        return True
    return bool(user.supabase_id and request.session.get("supabase_verified_id") == str(user.supabase_id))


def mark_session(request, user):
    if user.supabase_id:
        request.session["supabase_verified_id"] = str(user.supabase_id)
    elif settings.DEBUG and user.email.lower().endswith("@medlife.test"):
        request.session["demo_verified"] = True


def verified_account(email, password):
    tokens = auth_request("token?grant_type=password", "POST", {"email": email, "password": password})
    token = tokens.get("access_token") if isinstance(tokens, dict) else None
    if not isinstance(token, str) or not token:
        raise PermissionDenied("Supabase sign-in failed.")
    identity = auth_request("user", token=token)
    try:
        supabase_id = UUID(identity["id"])
    except (KeyError, ValueError, TypeError):
        raise PermissionDenied("Supabase identity could not be verified.") from None
    if identity.get("email", "").lower() != email:
        raise PermissionDenied("Supabase identity does not match this account.")
    user = User.objects.filter(supabase_id=supabase_id, email__iexact=email, is_active=True).first()
    if user is None and not User.objects.filter(email__iexact=email).exists():
        metadata = identity.get("user_metadata") or {}
        if isinstance(metadata, dict) and metadata.get("medlife_registration") is True:
            from django.db import transaction
            from .services import patient_details, record
            from .email_delivery import enqueue
            details = patient_details(metadata)
            with transaction.atomic():
                user = User(username=email, email=email, first_name=details["name"], supabase_id=supabase_id, role="patient")
                user.set_unusable_password()
                user.save()
                Patient.objects.create(account=user, **details)
                enqueue("registration", user.pk, account=user)
                record(user, "Sign up", user)
    if not user:
        raise PermissionDenied("This Supabase identity has no assigned MedLife account or role.")
    return user
