"""Create the supplied CMS tables in an isolated local demo database only."""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from clinic.cms_models import CmsPage, CmsSection, CmsMedia, Faq, Announcement, CmsMenuItem


class Command(BaseCommand):
    help = "Create CMS tables only in the disposable local Docker or localhost database."

    def handle(self, *args, **options):
        config = settings.DATABASES["default"]
        if not settings.DEBUG or config["HOST"] not in ("db", "localhost", "127.0.0.1") or config["NAME"] != "medlife":
            raise CommandError("CMS local setup requires the MedLife development database.")
        models = [CmsPage, CmsSection, CmsMedia, Faq, Announcement, CmsMenuItem]
        existing = set(connection.introspection.table_names())
        if any(model._meta.db_table in existing for model in models):
            raise CommandError("One or more CMS tables already exist. No tables were changed.")
        with connection.schema_editor() as editor:
            for model in models:
                editor.create_model(model)
        self.stdout.write(self.style.SUCCESS("Created six CMS tables in the local development database."))
