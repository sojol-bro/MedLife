import time
from django.core.management import call_command
from django.core.management.base import BaseCommand
from clinic.email_delivery import deliver_one


class Command(BaseCommand):
    help = "Process committed email deliveries and schedule appointment reminders."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Schedule reminders and drain due deliveries, then exit.")

    def handle(self, *args, **options):
        next_reminders = 0
        while True:
            if time.monotonic() >= next_reminders:
                call_command("reminders")
                next_reminders = time.monotonic() + 300
            if not deliver_one():
                if options["once"]:
                    return
                time.sleep(3)
