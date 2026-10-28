from django.db import migrations


class Migration(migrations.Migration):
    """Must run before the appointments models are created.

    ExclusionConstraint relies on the btree_gist extension (it gives GiST the
    `=` operator for scalar columns such as the doctor id). CREATE EXTENSION is
    transactional in PostgreSQL, so this is safe inside a migration.
    """

    dependencies = []

    operations = [
        migrations.RunSQL(
            sql="CREATE EXTENSION IF NOT EXISTS btree_gist",
            reverse_sql=migrations.RunSQL.noop,
        ),
    ]
