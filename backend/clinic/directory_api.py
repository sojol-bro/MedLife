"""Branch-scoped directory CMS backed by Supabase PostgREST."""
import re
from decimal import Decimal, InvalidOperation
from uuid import uuid4

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import transaction
from rest_framework.decorators import api_view
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError
from rest_framework.response import Response

from .models import DirectoryAssignment, Doctor, User
from .identity import verified_session
from .supabase_gateway import SupabaseConflict, SupabaseUnavailable, rest


class PartialWrite(APIException):
    status_code = 502
    default_detail = "Supabase saved part of this change. Reload the directory and contact an administrator."


STAFF_ROLES = {"reception", "lab_technician", "report_reviewer", "finance_officer", "branch_manager"}
DOCTOR_FIELDS = ("full_name", "doctor_code", "registration_number", "department_id", "qualification", "specialization", "biography", "phone", "email")


def manager(request):
    user = request.user
    if not user.is_authenticated or not user.is_active or user.role != "manager" or not user.branch_id or not verified_session(request):
        raise PermissionDenied("A branch manager account is required.")
    return user


def branch_id(user):
    return mapped_branch(user.branch.name)


def mapped_branch(local_name):
    mapping = dict(part.split(":", 1) for part in settings.SUPABASE_BRANCH_MAP.split(",") if ":" in part)
    code = mapping.get(local_name)
    if not code or not re.fullmatch(r"[A-Za-z0-9_-]{1,30}", code):
        raise SupabaseUnavailable("Map this manager's local branch in SUPABASE_BRANCH_MAP.")
    rows = rest("branches", {"select": "id", "code": "eq." + code, "is_active": "eq.true", "limit": "1"})
    if len(rows) != 1:
        raise SupabaseUnavailable("The manager's mapped Supabase branch is unavailable.")
    return rows[0]["id"]


def integer(value, label):
    if isinstance(value, bool) or not str(value).isdecimal() or not 0 < int(value) < 2**63:
        raise ValidationError({label: "Choose a valid record."})
    return int(value)


def field(data, name, limit, required=False):
    value = data.get(name)
    if value is None and not required:
        return None
    if not isinstance(value, str):
        raise ValidationError({name: "Enter text."})
    value = value.strip()
    if (required and not value) or len(value) > limit:
        raise ValidationError({name: f"Enter 1 to {limit} characters."})
    return value or None


def email_field(data, required=False):
    value = field(data, "email", 254, required)
    if value:
        try:
            validate_email(value)
        except DjangoValidationError:
            raise ValidationError({"email": "Enter a valid email address."}) from None
    return value.lower() if value else None


def fee_field(data):
    try:
        fee = Decimal(str(data.get("consultation_fee", "")))
    except (InvalidOperation, ValueError):
        raise ValidationError({"consultation_fee": "Enter a whole taka amount."}) from None
    if not fee.is_finite() or fee < 0 or fee > 1_000_000 or fee != fee.to_integral_value():
        raise ValidationError({"consultation_fee": "Enter a whole taka amount from 0 to 1000000."})
    return int(fee)


def doctor_data(data):
    if not isinstance(data, dict):
        raise ValidationError({"detail": "Enter doctor details."})
    result = {
        "full_name": field(data, "full_name", 150, True),
        "doctor_code": field(data, "doctor_code", 30, True),
        "registration_number": field(data, "registration_number", 100, True),
        "department_id": integer(data.get("department_id"), "department_id"),
        "qualification": field(data, "qualification", 1000),
        "specialization": field(data, "specialization", 150),
        "biography": field(data, "biography", 4000),
        "phone": field(data, "phone", 20),
        "email": email_field(data),
    }
    if not re.fullmatch(r"[A-Za-z0-9_-]{2,30}", result["doctor_code"]):
        raise ValidationError({"doctor_code": "Use 2–30 letters, numbers, hyphens or underscores."})
    department = rest("departments", {"select": "id,name", "id": "eq." + str(result["department_id"]), "is_active": "eq.true", "limit": "1"})
    if not department:
        raise ValidationError({"department_id": "Choose an active department."})
    return result, department[0]["name"]


def unique_doctor_email(email, current_id=None):
    if email:
        matches = rest("doctors", {"select": "id", "email": "eq." + email, "limit": "2"})
        if any(row["id"] != current_id for row in matches):
            raise SupabaseConflict("A doctor with this email already exists.")


def staff_data(data):
    if not isinstance(data, dict):
        raise ValidationError({"detail": "Enter staff details."})
    role = field(data, "role", 32, True)
    if role not in STAFF_ROLES:
        raise ValidationError({"role": "Choose a listed staff role."})
    department = data.get("department_id")
    if department not in (None, ""):
        department = integer(department, "department_id")
        if not rest("departments", {"select": "id", "id": "eq." + str(department), "is_active": "eq.true", "limit": "1"}):
            raise ValidationError({"department_id": "Choose an active department."})
    else:
        department = None
    return {
        "full_name": field(data, "full_name", 120, True),
        "role": role,
        "department_id": department,
        "email": email_field(data, True),
        "phone": field(data, "phone", 30),
    }


def one(table, pk, select="*"):
    rows = rest(table, {"select": select, "id": "eq." + str(pk), "limit": "1"})
    if not rows:
        raise ValidationError({"detail": "Record not found."})
    return rows[0]


def assignment(doctor_id, bid):
    rows = rest("doctor_branches", {"select": "id,doctor_id,branch_id,consultation_fee,is_active", "doctor_id": "eq." + str(doctor_id), "branch_id": "eq." + str(bid), "limit": "1"})
    if not rows:
        raise PermissionDenied("This doctor is not assigned to your branch.")
    return rows[0]


def mirror(row, active, specialty):
    """Local mirror preserves booking IDs; it does not create a login."""
    with transaction.atomic():
        doctor = Doctor.objects.select_for_update().filter(supabase_id=row["id"]).first()
        if doctor is None:
            username = "mirrored-doctor-" + str(row["id"])
            account = User(username=username, email=username + "@medlife.invalid", first_name=row["full_name"][:150], role="doctor", is_active=False)
            account.set_unusable_password()
            account.save()
            doctor = Doctor(account=account, supabase_id=row["id"])
        doctor.name = row["full_name"][:90]
        doctor.specialty = (row.get("specialization") or specialty or "General")[:80]
        doctor.is_active = bool(active and row.get("is_active"))
        doctor.save()
        return doctor


def mirror_assignment(doctor, local_branch, assigned):
    DirectoryAssignment.objects.update_or_create(
        doctor=doctor, branch=local_branch,
        defaults={"fee": int(assigned["consultation_fee"]), "is_active": bool(assigned["is_active"])},
    )


def doctor_view(row, assigned, departments, shared=False):
    return {**row, "consultation_fee": assigned["consultation_fee"], "assignment_active": assigned["is_active"], "shared": shared, "department_name": departments.get(row["department_id"], "")}


@api_view(["GET"])
def departments(request):
    manager(request)
    branch_id(request.user)
    return Response(rest("departments", {"select": "id,name", "is_active": "eq.true", "order": "name"}))


@api_view(["GET", "POST"])
def doctors(request):
    user = manager(request)
    bid = branch_id(user)
    if request.method == "POST":
        details, specialty = doctor_data(request.data)
        amount = fee_field(request.data)
        unique_doctor_email(details["email"])
        created = rest("doctors", method="POST", payload={**details, "is_active": True})[0]
        try:
            assigned = rest("doctor_branches", method="POST", payload={"doctor_id": created["id"], "branch_id": bid, "consultation_fee": amount, "is_active": True})[0]
        except APIException:
            raise PartialWrite(f"Doctor profile #{created['id']} was created, but its branch assignment failed. Contact an administrator.") from None
        local = mirror(created, True, specialty)
        mirror_assignment(local, user.branch, assigned)
        return Response(doctor_view(created, assigned, {details["department_id"]: specialty}), status=201)
    assigned = rest("doctor_branches", {"select": "id,doctor_id,branch_id,consultation_fee,is_active", "branch_id": "eq." + str(bid), "order": "id.desc", "limit": "500"})
    if not assigned:
        return Response({"results": []})
    ids = sorted({a["doctor_id"] for a in assigned})
    doctors_by_id = {row["id"]: row for row in rest("doctors", {"select": ",".join(("id", *DOCTOR_FIELDS, "is_active")), "id": "in.(" + ",".join(map(str, ids)) + ")"})}
    departments_by_id = {row["id"]: row["name"] for row in rest("departments", {"select": "id,name"})}
    all_assignments = rest("doctor_branches", {"select": "doctor_id,branch_id,is_active", "doctor_id": "in.(" + ",".join(map(str, ids)) + ")"})
    query = request.query_params.get("q", "").strip().lower()[:100]
    results = []
    for a in assigned:
        row = doctors_by_id.get(a["doctor_id"])
        if not row:
            continue
        if query and query not in (row["full_name"] + " " + row["doctor_code"] + " " + row["registration_number"]).lower():
            continue
        shared = any(other["branch_id"] != bid and other["is_active"] for other in all_assignments if other["doctor_id"] == row["id"])
        results.append(doctor_view(row, a, departments_by_id, shared))
        local = mirror(row, any(other["is_active"] for other in all_assignments if other["doctor_id"] == row["id"]), departments_by_id.get(row["department_id"], ""))
        mirror_assignment(local, user.branch, a)
    return Response({"results": results})


@api_view(["PATCH", "DELETE"])
def doctor_detail(request, pk):
    user = manager(request)
    bid = branch_id(user)
    pk = integer(pk, "id")
    current = one("doctors", pk)
    assigned = assignment(pk, bid)
    if request.method == "DELETE":
        assigned = rest("doctor_branches", {"id": "eq." + str(assigned["id"])}, "PATCH", {"is_active": False})[0]
        remaining = rest("doctor_branches", {"select": "is_active", "doctor_id": "eq." + str(pk)})
        local = mirror(current, any(row["is_active"] for row in remaining), "")
        mirror_assignment(local, user.branch, assigned)
        return Response({"ok": True})
    data = request.data
    if not isinstance(data, dict):
        raise ValidationError({"detail": "Enter doctor details."})
    if "is_active" in data and any(name in data for name in (*DOCTOR_FIELDS, "consultation_fee")):
        raise ValidationError({"detail": "Change status separately from profile details."})
    details = None
    if any(name in data for name in (*DOCTOR_FIELDS, "consultation_fee")):
        merged = {**current, "consultation_fee": assigned["consultation_fee"], **data}
        details, specialty = doctor_data(merged)
        amount = fee_field(merged)
        unique_doctor_email(details["email"], pk)
        all_assignments = rest("doctor_branches", {"select": "branch_id,is_active", "doctor_id": "eq." + str(pk)})
        shared = any(a["branch_id"] != bid and a["is_active"] for a in all_assignments)
        if shared and any(details[name] != current.get(name) for name in DOCTOR_FIELDS):
            raise PermissionDenied("Shared doctor profile fields require an administrator; you can change this branch's fee.")
    else:
        specialty = ""
        shared = False
    if "is_active" in data:
        if type(data["is_active"]) is not bool:
            raise ValidationError({"is_active": "Choose active or inactive."})
        if data["is_active"] and not current["is_active"]:
            raise SupabaseConflict("This doctor is inactive globally. Ask an administrator to restore the profile.")
        assigned = rest("doctor_branches", {"id": "eq." + str(assigned["id"])}, "PATCH", {"is_active": data["is_active"]})[0]
    if details is not None:
        if not shared:
            current = rest("doctors", {"id": "eq." + str(pk)}, "PATCH", details)[0]
        try:
            assigned = rest("doctor_branches", {"id": "eq." + str(assigned["id"])}, "PATCH", {"consultation_fee": amount})[0]
        except APIException:
            raise PartialWrite("The doctor profile may have changed, but the branch fee was not saved. Reload and review the record.") from None
    remaining = rest("doctor_branches", {"select": "is_active", "doctor_id": "eq." + str(pk)})
    local = mirror(current, any(row["is_active"] for row in remaining), specialty)
    mirror_assignment(local, user.branch, assigned)
    return Response(doctor_view(current, assigned, {}))


@api_view(["GET", "POST"])
def staff(request):
    user = manager(request)
    bid = branch_id(user)
    if request.method == "POST":
        details = staff_data(request.data)
        details.update(branch_id=bid, staff_code="STF-" + uuid4().hex[:12].upper(), is_active=True)
        return Response(rest("staff_directory", method="POST", payload=details)[0], status=201)
    rows = rest("staff_directory", {"select": "id,staff_code,full_name,role,branch_id,department_id,email,phone,is_active", "branch_id": "eq." + str(bid), "order": "id.desc", "limit": "500"})
    query = request.query_params.get("q", "").strip().lower()[:100]
    return Response({"results": [row for row in rows if not query or query in (row["full_name"] + " " + row["email"] + " " + row["role"]).lower()]})


@api_view(["PATCH", "DELETE"])
def staff_detail(request, pk):
    user = manager(request)
    bid = branch_id(user)
    pk = integer(pk, "id")
    rows = rest("staff_directory", {"select": "*", "id": "eq." + str(pk), "branch_id": "eq." + str(bid), "limit": "1"})
    if not rows:
        raise PermissionDenied("This staff member is not assigned to your branch.")
    if request.method == "DELETE":
        payload = {"is_active": False}
    else:
        data = request.data
        if not isinstance(data, dict):
            raise ValidationError({"detail": "Enter staff details."})
        payload = staff_data({**rows[0], **data}) if any(key in data for key in ("full_name", "role", "email", "phone", "department_id")) else {}
        if "is_active" in data:
            if type(data["is_active"]) is not bool:
                raise ValidationError({"is_active": "Choose active or inactive."})
            payload["is_active"] = data["is_active"]
        if not payload:
            raise ValidationError({"detail": "No changes supplied."})
    updated = rest("staff_directory", {"id": "eq." + str(pk), "branch_id": "eq." + str(bid)}, "PATCH", payload)
    if not updated:
        raise SupabaseConflict("This staff record changed. Reload and try again.")
    return Response(updated[0])
