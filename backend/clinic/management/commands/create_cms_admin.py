"""Create the first CMS superuser from private environment variables."""
import os
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.conf import settings
from clinic.models import User


class Command(BaseCommand):
    help = "Create a CMS superuser using MEDLIFE_ADMIN_EMAIL and MEDLIFE_ADMIN_PASSWORD."

    @transaction.atomic
    def handle(self, *args, **options):
        email = os.getenv("MEDLIFE_ADMIN_EMAIL", "").strip().lower()
        password = os.getenv("MEDLIFE_ADMIN_PASSWORD", "")
        if not settings.DEBUG or not email.endswith("@medlife.test"):
            raise CommandError("Local CMS admin passwords are available only in DEBUG for @medlife.test accounts.")
        if not email or not password:
            raise CommandError("Set MEDLIFE_ADMIN_EMAIL and MEDLIFE_ADMIN_PASSWORD privately.")
        if User.objects.filter(email__iexact=email).exists():
            raise CommandError("Account already exists. No permissions or password were changed.")
        user = User(username=email, email=email, role="manager", is_staff=True, is_superuser=True)
        try:
            validate_password(password, user)
        except ValidationError as exc:
            raise CommandError("Admin password does not meet Django password rules.") from exc
        user.set_password(password)
        user.save()
        self.stdout.write(self.style.SUCCESS("CMS superuser created."))
