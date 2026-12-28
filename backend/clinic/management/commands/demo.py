import os
from django.core.management.base import BaseCommand
from clinic.services import *


class Command(BaseCommand):
    @transaction.atomic
    def handle(self, *args, **kwargs):
        pw = os.environ["DEMO_PASSWORD"]
        assert len(pw) >= 10
        branches = [
            Branch.objects.get_or_create(name=name, defaults={"address": addr})[0]
            for name, addr in [
                ("Dhaka", "Dhanmondi, Road 8"),
                ("Faridpur", "Station Road"),
                ("Rajbari", "College Road"),
            ]
        ]

        def user(key, name, role):
            email = key + "@medlife.test"
            u, new = User.objects.get_or_create(
                username=email,
                defaults=dict(
                    email=email,
                    first_name=name,
                    role=role,
                    branch=None if role == "patient" else branches[0],
                ),
            )
            if new:
                u.set_password(pw)
                u.save()
            return u

        for role in "reception lab reviewer finance manager".split():
            user(role, role.title(), role)
        p = Patient.objects.get_or_create(
            account=user("patient", "Nila", "patient"),
            defaults=dict(name="Nila Karim", phone="01000000011", dob="1997-01-12"),
        )[0]
        for i, (name, specialty) in enumerate(
            [
                ("Dr. Ayesha Noor", "General Medicine"),
                ("Dr. Arif Khan", "Cardiology"),
                ("Dr. Nadia Ali", "Pediatrics"),
            ]
        ):
            doc = Doctor.objects.get_or_create(
                account=user(["doctor", "arif", "nadia"][i], name, "doctor"),
                defaults=dict(name=name, specialty=specialty, portrait=i),
            )[0]
            for day in range(7):
                for j, b in enumerate(branches):
                    start = tz.localtime().replace(
                        hour=[9, 14, 21][j], minute=0, second=0, microsecond=0
                    ) + timedelta(days=day)
                    if Session.objects.filter(
                        doctor=doc, period__startswith=start
                    ).exists():
                        continue
                    s = schedule(doc, b, start, 10, 700 + i * 200 + j * 50)
                    if day == i and j == 0:
                        v = Visit.objects.create(
                            patient=p,
                            session=s,
                            slot=s.slot_set.order_by("start").first(),
                            state="Waiting" if i == 0 else "Booked",
                            serial=1 if i == 0 else None,
                        )
                        if not i:
                            Report.objects.create(visit=v, test="Complete blood count")
