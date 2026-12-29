"""Deliberately assign a verified Supabase Auth identity to a Django staff role."""
import os
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from clinic.models import Branch, User


class Command(BaseCommand):
    help = "Create a local staff account for an existing Supabase Auth user. Reads MEDLIFE_LINK_* environment variables."

    @transaction.atomic
    def handle(self, *args, **options):
        email = os.getenv("MEDLIFE_LINK_EMAIL", "").strip().lower()
        role = os.getenv("MEDLIFE_LINK_ROLE", "").strip()
        branch_name = os.getenv("MEDLIFE_LINK_BRANCH", "").strip()
        raw_id = os.getenv("MEDLIFE_LINK_USER_ID", "").strip()
        try:
            uid = UUID(raw_id)
        except ValueError:
            raise CommandError("Set MEDLIFE_LINK_USER_ID to the existing Supabase Auth user's UUID.") from None
        if not email or "@" not in email or role not in {"manager", "reception", "lab", "reviewer", "finance"}:
            raise CommandError("Set MEDLIFE_LINK_EMAIL and a supported MEDLIFE_LINK_ROLE.")
        branch = Branch.objects.filter(name=branch_name).first()
        if not branch:
            raise CommandError("MEDLIFE_LINK_BRANCH must name an existing local branch.")
        if User.objects.filter(email__iexact=email).exists() or User.objects.filter(supabase_id=uid).exists():
            raise CommandError("Account or identity is already linked. No role was changed.")
        user = User(username=email, email=email, role=role, branch=branch, supabase_id=uid, is_active=True)
        user.set_unusable_password()
        user.save()
        self.stdout.write(self.style.SUCCESS("Supabase identity linked to the assigned local staff role."))
