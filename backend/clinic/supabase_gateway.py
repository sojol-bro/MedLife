"""Server-side Supabase HTTP access. No elevated key reaches the browser."""
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from rest_framework.exceptions import APIException, ValidationError


class SupabaseUnavailable(APIException):
    status_code = 503
    default_detail = "Supabase is not configured or the connection is unavailable."


class SupabaseConflict(APIException):
    status_code = 409
    default_detail = "A record with this code, registration number, or email already exists."


def _origin():
    url = settings.SUPABASE_URL
    if not url.startswith("https://") or "/" in url[8:]:
        raise SupabaseUnavailable("Set a valid HTTPS SUPABASE_URL on the server.")
    return url


def _send(path, headers, method="GET", payload=None, params=None):
    url = _origin() + path
    if params:
        url += "?" + urlencode(params)
    data = json.dumps(payload).encode() if payload is not None else None
    request = Request(url, data=data, headers={"Accept": "application/json", "Content-Type": "application/json", **headers}, method=method)
    try:
        with urlopen(request, timeout=8) as response:
            raw = response.read(2_000_000)
            return json.loads(raw) if raw else None
    except HTTPError as error:
        # Never return key material or upstream response bodies to the client.
        if error.code == 409:
            raise SupabaseConflict() from None
        if error.code in (400, 422):
            try:
                body = json.loads(error.read(4096))
            except (ValueError, UnicodeError):
                body = {}
            if body.get("code") == "23505":
                raise SupabaseConflict() from None
            raise ValidationError({"detail": "Supabase rejected the submitted fields."}) from None
        if error.code == 404:
            raise ValidationError({"detail": "The Supabase record was not found."}) from None
        raise SupabaseUnavailable("Supabase rejected the server connection or is unavailable.") from None
    except (URLError, TimeoutError, ValueError, UnicodeError):
        raise SupabaseUnavailable() from None


def server_headers():
    key = settings.SUPABASE_SECRET_KEY or settings.SUPABASE_SERVICE_ROLE_KEY
    if key.startswith("sb_secret_"):
        return {"apikey": key}
    elif key.startswith("eyJ") and key.count(".") == 2:
        return {"apikey": key, "Authorization": "Bearer " + key}
    else:
        raise SupabaseUnavailable("Set SUPABASE_SECRET_KEY or a legacy SUPABASE_SERVICE_ROLE_KEY on the server.")


def rest(table, params=None, method="GET", payload=None):
    headers = server_headers()
    headers["Prefer"] = "return=representation"
    if table not in {"branches", "departments", "doctors", "doctor_branches", "staff_directory"}:
        raise ValueError("Unsupported Supabase table")
    return _send("/rest/v1/" + table, headers, method, payload, params)


def auth_request(path, method="GET", payload=None, token=None):
    key = settings.SUPABASE_PUBLISHABLE_KEY
    if not (key.startswith("sb_publishable_") or (key.startswith("eyJ") and key.count(".") == 2)):
        raise SupabaseUnavailable("Set SUPABASE_PUBLISHABLE_KEY on the server for account sign-in.")
    headers = {"apikey": key}
    if token:
        headers["Authorization"] = "Bearer " + token
    return _send("/auth/v1/" + path, headers, method, payload)
