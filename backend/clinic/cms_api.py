"""CMS API for the pre-existing Supabase tables."""
from django.db import IntegrityError, transaction
from django.conf import settings
from django.db.models import Q
from django.shortcuts import get_object_or_404
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from uuid import uuid4
from django.utils import timezone
from django.utils.text import slugify
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError, APIException
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from .cms_models import CmsPage, CmsSection, CmsMedia, Faq, Announcement, CmsMenuItem
from .services import record
from .supabase_gateway import server_headers, SupabaseUnavailable


class Conflict(APIException):
    status_code = 409
    default_detail = "This content changed. Reload it before saving."


class Unavailable(APIException):
    status_code = 503
    default_detail = "CMS tables have not been configured for this database."


class PageSerializer(serializers.ModelSerializer):
    class Meta:
        model = CmsPage
        fields = ["id", "slug", "title", "status", "seo_title", "seo_description", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_slug(self, value):
        if not value or slugify(value) != value:
            raise serializers.ValidationError("Use lowercase letters, numbers and hyphens.")
        return value


class SectionSerializer(serializers.ModelSerializer):
    class Meta:
        model = CmsSection
        fields = ["id", "page", "section_key", "heading", "body", "settings", "sort_order", "is_published", "updated_at"]
        read_only_fields = ["id", "updated_at"]

    def validate_settings(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("Settings must be a JSON object.")
        return value

    def validate(self, attrs):
        page = attrs.get("page", getattr(self.instance, "page", None))
        key = attrs.get("section_key", getattr(self.instance, "section_key", None))
        qs = CmsSection.objects.filter(page=page, section_key=key)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError({"section_key": "This section key already exists on this page."})
        if attrs.get("is_published") and page.status != "published":
            raise serializers.ValidationError({"is_published": "Publish the page first."})
        return attrs


class FaqSerializer(serializers.ModelSerializer):
    class Meta:
        model = Faq
        fields = ["id", "question", "answer", "category", "sort_order", "is_published", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class AnnouncementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Announcement
        fields = ["id", "title", "message", "status", "starts_at", "ends_at", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, attrs):
        start = attrs.get("starts_at", getattr(self.instance, "starts_at", None))
        end = attrs.get("ends_at", getattr(self.instance, "ends_at", None))
        if start and end and end <= start:
            raise serializers.ValidationError({"ends_at": "End time must follow start time."})
        return attrs


class MenuSerializer(serializers.ModelSerializer):
    class Meta:
        model = CmsMenuItem
        fields = ["id", "label", "href", "parent", "sort_order", "is_published", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_href(self, value):
        if value.startswith("/#/") and len(value) > 3 and ".." not in value:
            return value
        if value.startswith("https://") and "." in value.split("/", 3)[2]:
            return value
        raise serializers.ValidationError("Use an internal /#/ route or an HTTPS URL.")

    def validate(self, attrs):
        parent = attrs.get("parent", getattr(self.instance, "parent", None))
        seen = {self.instance.pk} if self.instance else set()
        while parent:
            if parent.pk in seen:
                raise serializers.ValidationError({"parent": "Menu items cannot contain a cycle."})
            seen.add(parent.pk)
            parent = parent.parent
        return attrs


KINDS = {
    "pages": (CmsPage, PageSerializer),
    "sections": (CmsSection, SectionSerializer),
    "faqs": (Faq, FaqSerializer),
    "announcements": (Announcement, AnnouncementSerializer),
    "menu": (CmsMenuItem, MenuSerializer),
}


def editor(request):
    from .identity import verified_session
    user = request.user
    if not user.is_authenticated or not user.is_active or not user.is_superuser or not verified_session(request):
        raise PermissionDenied("CMS access requires an administrator account.")


def enabled():
    if not settings.CMS_ENABLED:
        raise Unavailable()


@api_view(["GET"])
@permission_classes([AllowAny])
def public(request):
    if not settings.CMS_ENABLED:
        return Response({"pages": [], "sections": [], "faqs": [], "announcements": [], "menu": []})
    now = timezone.now()
    pages = CmsPage.objects.filter(status="published").order_by("id")
    sections = CmsSection.objects.filter(page__in=pages, is_published=True).order_by("page_id", "sort_order", "id")
    announcements = Announcement.objects.filter(status="published").filter(Q(starts_at__isnull=True) | Q(starts_at__lte=now)).filter(Q(ends_at__isnull=True) | Q(ends_at__gt=now))
    return Response({
        "pages": PageSerializer(pages, many=True).data,
        "sections": SectionSerializer(sections, many=True).data,
        "faqs": FaqSerializer(Faq.objects.filter(is_published=True).order_by("sort_order", "id"), many=True).data,
        "announcements": AnnouncementSerializer(announcements.order_by("-created_at"), many=True).data,
        "menu": MenuSerializer(CmsMenuItem.objects.filter(is_published=True).order_by("sort_order", "id"), many=True).data,
    })


@api_view(["GET", "POST", "PUT", "DELETE"])
def content(request, kind, pk=None):
    editor(request)
    enabled()
    if kind not in KINDS:
        raise ValidationError({"detail": "Unknown content type."})
    model, serializer = KINDS[kind]
    if request.method == "GET":
        if pk:
            return Response(serializer(get_object_or_404(model, pk=pk)).data)
        rows = model.objects.order_by("-id")
        query = request.query_params.get("q", "")[:100]
        field = {"pages": "title", "sections": "heading", "faqs": "question", "announcements": "title", "menu": "label"}[kind]
        if query:
            rows = rows.filter(**{field + "__icontains": query})
        status = request.query_params.get("status")
        if status:
            rows = rows.filter(**{("is_published" if kind in ("sections", "faqs", "menu") else "status"): status == "published" if kind in ("sections", "faqs", "menu") else status})
        raw_offset = request.query_params.get("offset", "0")
        if not raw_offset.isdecimal():
            raise ValidationError({"offset": "Use a nonnegative offset."})
        offset = min(int(raw_offset), 100000)
        return Response({"count": rows.count(), "results": serializer(rows[offset:offset + 25], many=True).data})
    with transaction.atomic():
        item = get_object_or_404(model.objects.select_for_update(), pk=pk) if pk else None
        if item and request.data.get("updated_at") != serializer(item).data["updated_at"]:
            raise Conflict()
        if request.method == "DELETE":
            if kind == "pages" and item.status == "published":
                raise ValidationError({"detail": "Archive the page before deleting it."})
            record(request.user, "CMS delete", request.user, reason=f"{kind} #{pk}")
            item.delete()
            return Response(status=204)
        data = request.data.copy()
        data.pop("updated_at", None)
        if kind in ("pages", "announcements") and data.get("status") not in (None, "draft", "published", "archived"):
            raise ValidationError({"status": "Choose draft, published or archived."})
        if kind in ("pages", "announcements") and data.get("status") == "published" and (not item or item.status != "published") and not data.pop("confirm_publish", False):
            raise ValidationError({"detail": "Confirm publication before publishing."})
        if kind in ("sections", "faqs", "menu") and data.get("is_published") and (not item or not item.is_published) and not data.pop("confirm_publish", False):
            raise ValidationError({"detail": "Confirm publication before publishing."})
        form = serializer(item, data=data, partial=bool(item))
        form.is_valid(raise_exception=True)
        try:
            saved = form.save()
        except IntegrityError:
            raise Conflict("A unique title or key already exists.")
        record(request.user, "CMS update" if item else "CMS create", request.user, reason=f"{kind} #{saved.pk}")
        return Response(serializer(saved).data, status=200 if item else 201)


def storage_request(path, method="GET", data=None, mime=None):
    if not settings.SUPABASE_URL:
        raise SupabaseUnavailable("Supabase Storage is not configured.")
    headers = server_headers()
    if mime:
        headers["Content-Type"] = mime
    request = Request(settings.SUPABASE_URL + "/storage/v1/" + path,
                      data=data, headers=headers, method=method)
    try:
        with urlopen(request, timeout=12) as response:
            return response.read()
    except (HTTPError, URLError, TimeoutError):
        raise APIException("Storage request failed. Check the bucket and try again.") from None


@api_view(["GET", "POST", "DELETE"])
def media(request, pk=None):
    editor(request)
    enabled()
    if request.method == "GET":
        q = request.query_params.get("q", "")[:100]
        rows = CmsMedia.objects.filter(bucket_name="cms-media").order_by("-id")
        if q:
            rows = rows.filter(Q(alt_text__icontains=q) | Q(storage_path__icontains=q))
        return Response([{
            "id": row.pk, "alt_text": row.alt_text, "mime_type": row.mime_type,
            "file_size_bytes": row.file_size_bytes, "bucket_name": row.bucket_name,
            "storage_path": row.storage_path,
            "url": settings.SUPABASE_URL + "/storage/v1/object/public/cms-media/" + quote(row.storage_path, safe="/")
            if settings.SUPABASE_URL else "",
        } for row in rows[:100]])
    if request.method == "DELETE":
        with transaction.atomic():
            row = get_object_or_404(CmsMedia.objects.select_for_update(), pk=pk, bucket_name="cms-media")
            path = row.storage_path
            row.delete()
            record(request.user, "CMS media delete", request.user, reason=f"media #{pk}")
            transaction.on_commit(lambda: storage_request("object/cms-media/" + quote(path, safe="/"), "DELETE"))
        return Response(status=204)
    file = request.FILES.get("file")
    if not file or file.size > 5 * 1024 * 1024 or file.size == 0:
        raise ValidationError({"file": "Choose an image smaller than 5 MB."})
    mime = file.content_type
    if mime not in ("image/jpeg", "image/png", "image/webp"):
        raise ValidationError({"file": "Use a JPEG, PNG or WebP image."})
    data = file.read()
    signatures = {
        "image/jpeg": data.startswith(b"\xff\xd8\xff"),
        "image/png": data.startswith(b"\x89PNG\r\n\x1a\n"),
        "image/webp": data.startswith(b"RIFF") and data[8:12] == b"WEBP",
    }
    if not signatures[mime]:
        raise ValidationError({"file": "File contents do not match the image type."})
    alt = str(request.data.get("alt_text", "")).strip()
    if not alt or len(alt) > 250:
        raise ValidationError({"alt_text": "Describe this image in 250 characters or fewer."})
    extension = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}[mime]
    path = f"cms/{uuid4().hex}.{extension}"
    storage_request("object/cms-media/" + path, "POST", data, mime)
    try:
        with transaction.atomic():
            row = CmsMedia.objects.create(bucket_name="cms-media", storage_path=path,
                alt_text=alt, mime_type=mime, file_size_bytes=file.size)
            record(request.user, "CMS media upload", request.user, reason=f"media #{row.pk}")
    except Exception:
        storage_request("object/cms-media/" + path, "DELETE")
        raise
    return Response({"id": row.pk, "storage_path": path}, status=201)
