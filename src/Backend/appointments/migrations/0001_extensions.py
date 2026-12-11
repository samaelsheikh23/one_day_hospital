from django.contrib.postgres.operations import BtreeGistExtension
from django.db import migrations


class Migration(migrations.Migration):
    """Needed by the double-booking exclusion constraint (doctor = AND range &&)."""

    dependencies = []

    operations = [BtreeGistExtension()]
