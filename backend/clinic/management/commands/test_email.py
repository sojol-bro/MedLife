from smtplib import SMTPException

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from clinic.email_delivery import config_issue, message, recipient_issue


class Command(BaseCommand):
    help = "Preview a test email or explicitly send to the configured verified recipient."

    def add_arguments(self, parser):
        parser.add_argument("--to", required=True)
        mode = parser.add_mutually_exclusive_group()
        mode.add_argument("--dry-run", action="store_true")
        mode.add_argument("--send", action="store_true")

    def handle(self, *args, **options):
        address = options["to"].strip()
        if recipient_issue(address):
            raise CommandError("Supply a valid, non-fictional email address.")
        issue = config_issue()
        msg = message("test", address)
        if not options["send"]:
            self.stdout.write(msg.body)
            self.stdout.write(msg.alternatives[0].content)
            self.stdout.write("SMTP configuration: " + (issue or "ready (credentials not authenticated)"))
            return
        if issue or not settings.BOOKING_EMAILS:
            raise CommandError(issue or "Delivery disabled.")
        if address != settings.EMAIL_TEST_RECIPIENT:
            raise CommandError("Recipient must match the operator-verified EMAIL_TEST_RECIPIENT.")
        try:
            if msg.send() != 1:
                raise CommandError("SMTP did not accept the message.")
        except (OSError, SMTPException):
            raise CommandError("Test delivery failed. Check Gmail and network settings.") from None
        self.stdout.write("Test message accepted.")
