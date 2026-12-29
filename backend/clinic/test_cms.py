from django.db import connection
from django.test import TransactionTestCase, override_settings
from rest_framework.test import APIClient
from .cms_models import CmsPage, CmsSection, CmsMedia, Faq, Announcement, CmsMenuItem
from .models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from unittest.mock import patch


@override_settings(CMS_ENABLED=True, DEBUG=True)
class CmsApiTests(TransactionTestCase):
    tables = [CmsPage, CmsSection, CmsMedia, Faq, Announcement, CmsMenuItem]

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with connection.schema_editor() as editor:
            for model in cls.tables:
                editor.create_model(model)

    @classmethod
    def tearDownClass(cls):
        with connection.schema_editor() as editor:
            for model in reversed(cls.tables):
                editor.delete_model(model)
        super().tearDownClass()

    def setUp(self):
        with connection.cursor() as cursor:
            cursor.execute("TRUNCATE TABLE cms_sections, cms_media, cms_menu_items, faqs, announcements, cms_pages RESTART IDENTITY CASCADE")
        self.client = APIClient()
        self.admin = User.objects.create_superuser("cmsadmin", "cmsadmin@medlife.test", "ExamplePass!234")
        self.patient = User.objects.create_user("cmsvisitor", "cmsvisitor@example.org", "ExamplePass!234")
        self.client.force_authenticate(user=self.admin)
        session = self.client.session
        session["demo_verified"] = True
        session.save()

    def test_permissions_and_publication(self):
        self.client.force_authenticate(user=self.patient)
        self.assertEqual(self.client.get("/api/cms/pages/").status_code, 403)
        self.client.force_authenticate(user=self.admin)
        created = self.client.post("/api/cms/pages/", {"slug": "about-care", "title": "About care", "status": "draft"}, format="json")
        self.assertEqual(created.status_code, 201)
        page = created.json()
        self.assertEqual(APIClient().get("/api/cms/public/").json()["pages"], [])
        section = self.client.post("/api/cms/sections/", {"page": page["id"], "section_key": "hero", "heading": "Care", "is_published": True, "confirm_publish": True}, format="json")
        self.assertEqual(section.status_code, 400)
        published = self.client.put(f"/api/cms/pages/{page['id']}/", {"status": "published", "confirm_publish": True, "updated_at": page["updated_at"]}, format="json")
        self.assertEqual(published.status_code, 200)
        section = self.client.post("/api/cms/sections/", {"page": page["id"], "section_key": "hero", "heading": "Care", "is_published": True, "confirm_publish": True}, format="json")
        self.assertEqual(section.status_code, 201)
        public = APIClient().get("/api/cms/public/").json()
        self.assertEqual(len(public["pages"]), 1)
        self.assertEqual(len(public["sections"]), 1)
        self.assertEqual(self.client.put(f"/api/cms/pages/{page['id']}/", {"title": "Old edit", "updated_at": page["updated_at"]}, format="json").status_code, 409)

    def test_validation(self):
        url = "/api/cms/pages/"
        self.assertEqual(self.client.post(url, {"slug": "Bad Slug", "title": "Bad"}, format="json").status_code, 400)
        self.assertEqual(self.client.post(url, {"slug": "good", "title": "Good"}, format="json").status_code, 201)
        self.assertEqual(self.client.post(url, {"slug": "good", "title": "Again"}, format="json").status_code, 400)
        self.assertEqual(self.client.post("/api/cms/announcements/", {"title": "Test", "message": "Public", "starts_at": "2030-01-02T00:00:00Z", "ends_at": "2030-01-01T00:00:00Z"}, format="json").status_code, 400)
        self.assertEqual(self.client.post("/api/cms/menu/", {"label": "Unsafe", "href": "javascript:alert(1)"}, format="json").status_code, 400)

    def test_media_validation_and_compensation(self):
        url = "/api/cms/media/"
        bad = SimpleUploadedFile("bad.txt", b"text", content_type="text/plain")
        self.assertEqual(self.client.post(url, {"file": bad, "alt_text": "Sample"}).status_code, 400)
        good = SimpleUploadedFile("photo.png", b"\x89PNG\r\n\x1a\nexample", content_type="image/png")
        with patch("clinic.cms_api.storage_request") as storage:
            with patch.object(CmsMedia.objects, "create", side_effect=RuntimeError("database down")):
                with self.assertRaises(RuntimeError):
                    self.client.post(url, {"file": good, "alt_text": "A fictional portrait"})
            self.assertEqual(storage.call_count, 2)
            self.assertEqual(storage.call_args.args[1], "DELETE")
        self.assertFalse(CmsMedia.objects.exists())

    def test_media_deletion_database_failure_keeps_reference(self):
        row = CmsMedia.objects.create(bucket_name="cms-media", storage_path="cms/example.png", alt_text="Fictional")
        with patch("clinic.cms_api.storage_request") as storage:
            with patch.object(CmsMedia, "delete", side_effect=RuntimeError("database down")):
                with self.assertRaises(RuntimeError):
                    self.client.delete(f"/api/cms/media/{row.pk}/")
            storage.assert_not_called()
        self.assertTrue(CmsMedia.objects.filter(pk=row.pk).exists())
