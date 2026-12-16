from django.db import migrations


def update_support_phone(apps, schema_editor):
    Setting = apps.get_model('core', 'SystemSetting')
    Setting.objects.filter(key='support_phone', value='+20 45 331 0000').update(value='01212100574')


class Migration(migrations.Migration):
    dependencies = [('core', '0004_clinic_hours_and_internal_medicine')]
    operations = [migrations.RunPython(update_support_phone, migrations.RunPython.noop)]
