"""Mappings for existing public CMS tables. Django does not create these tables."""
from django.db import models


class ExistingTable(models.Model):
    class Meta:
        abstract = True
        managed = False


class CmsPage(ExistingTable):
    slug = models.CharField(max_length=120, unique=True)
    title = models.CharField(max_length=200)
    status = models.CharField(max_length=16, default="draft")
    seo_title = models.CharField(max_length=200, null=True)
    seo_description = models.CharField(max_length=320, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta(ExistingTable.Meta):
        db_table = "cms_pages"


class CmsSection(ExistingTable):
    page = models.ForeignKey(CmsPage, on_delete=models.CASCADE, db_column="page_id")
    section_key = models.CharField(max_length=100)
    heading = models.CharField(max_length=200, null=True)
    body = models.TextField(null=True)
    settings = models.JSONField(default=dict)
    sort_order = models.IntegerField(default=0)
    is_published = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta(ExistingTable.Meta):
        db_table = "cms_sections"


class CmsMedia(ExistingTable):
    bucket_name = models.CharField(max_length=100)
    storage_path = models.CharField(max_length=500)
    alt_text = models.CharField(max_length=250, null=True)
    mime_type = models.CharField(max_length=100, null=True)
    file_size_bytes = models.BigIntegerField(null=True)
    uploaded_by = models.UUIDField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta(ExistingTable.Meta):
        db_table = "cms_media"


class Faq(ExistingTable):
    question = models.CharField(max_length=300)
    answer = models.TextField()
    category = models.CharField(max_length=100, null=True)
    sort_order = models.IntegerField(default=0)
    is_published = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta(ExistingTable.Meta):
        db_table = "faqs"


class Announcement(ExistingTable):
    title = models.CharField(max_length=200)
    message = models.TextField()
    status = models.CharField(max_length=16, default="draft")
    starts_at = models.DateTimeField(null=True)
    ends_at = models.DateTimeField(null=True)
    created_by = models.UUIDField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta(ExistingTable.Meta):
        db_table = "announcements"


class CmsMenuItem(ExistingTable):
    label = models.CharField(max_length=100)
    href = models.CharField(max_length=500)
    parent = models.ForeignKey("self", on_delete=models.CASCADE, null=True)
    sort_order = models.IntegerField(default=0)
    is_published = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta(ExistingTable.Meta):
        db_table = "cms_menu_items"
