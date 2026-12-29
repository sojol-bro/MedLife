"""Session authentication for the dedicated CMS entry point."""
from django.contrib.auth import login, logout
from django.conf import settings
from django.middleware.csrf import get_token
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from .identity import demo_login, verified_account, mark_session, verified_session
from rest_framework.exceptions import PermissionDenied, ValidationError


class AdminLoginLimit(AnonRateThrottle):
    rate = "10/min"


@never_cache
@api_view(["GET"])
@permission_classes([AllowAny])
def session(request):
    user = request.user
    authorized = user.is_authenticated and user.is_active and user.is_superuser and verified_session(request)
    return Response({"csrf": get_token(request), "authorized": authorized,
                     "name": user.first_name or user.email if authorized else ""})


@csrf_protect
@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([AdminLoginLimit])
def sign_in(request):
    SessionAuthentication().enforce_csrf(request)
    email = request.data.get("email", "")
    password = request.data.get("password", "")
    if not isinstance(email, str) or not isinstance(password, str) or len(email) > 254 or len(password) > 256:
        return Response({"detail": "Invalid email or password."}, status=400)
    email = email.strip().lower()
    user = demo_login(request, email, password)
    if user is None:
        if settings.DEBUG and email.endswith("@medlife.test"):
            return Response({"detail": "Invalid email or password."}, status=403)
        try:
            user = verified_account(email, password)
        except (PermissionDenied, ValidationError):
            user = None
    if not user or not user.is_active or not user.is_superuser:
        return Response({"detail": "Invalid email or password."}, status=403)
    login(request, user)
    mark_session(request, user)
    return Response({"authorized": True, "name": user.first_name or user.email})


@csrf_protect
@api_view(["POST"])
def sign_out(request):
    SessionAuthentication().enforce_csrf(request)
    logout(request)
    return Response({"ok": True})
