from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("clinic", "0002_support_requests")]
    operations = [
        migrations.RemoveConstraint(model_name="visit", name="one_patient_session"),
    ]
