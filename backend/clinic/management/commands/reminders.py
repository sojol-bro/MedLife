from django.core.management.base import BaseCommand
from clinic.services import *


class Command(BaseCommand):
    help = "Insert each in-app appointment reminder once. Run every five minutes."

    def handle(self, *args, **kwargs):
        now = tz.now()
        for pk in Visit.objects.filter(
            state="Booked", slot__start__range=(now, now + timedelta(hours=1))
        ).values_list("id", flat=True):
            with transaction.atomic():
                v = Visit.objects.select_for_update().get(pk=pk)
                if v.state == "Booked" and v.slot.start > tz.now():
                    Notice.objects.get_or_create(
                        key=f"reminder-{pk}",
                        defaults=dict(
                            patient=v.patient,
                            message=f"Upcoming visit at {v.session.branch.name} · {tz.localtime(v.slot.start):%H:%M}",
                        ),
                    )
                    enqueue("reminder", v.pk, visit=v)
