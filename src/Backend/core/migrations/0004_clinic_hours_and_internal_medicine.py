import datetime as dt

from django.db import migrations


def update_clinic(apps, schema_editor):
    Setting = apps.get_model('core', 'SystemSetting')
    Specialty = apps.get_model('specialties', 'Specialty')
    Doctor = apps.get_model('accounts', 'DoctorProfile')
    Schedule = apps.get_model('schedules', 'DoctorSchedule')
    User = apps.get_model('accounts', 'User')

    Setting.objects.filter(key='working_hours', value='Saturday – Thursday · 08:00 AM – 04:00 PM').update(
        value='Saturday – Thursday · 09:00 AM – 10:00 PM')

    # A new installation gets its entire directory from seed_demo on first launch.
    if not Specialty.objects.exists():
        return
    medicine = Specialty.objects.filter(name__iexact='Internal Medicine').order_by('-is_active', 'pk').first()
    if medicine is None:
        medicine = Specialty.objects.create(
            name='Internal Medicine', sort_order=1,
            description='Diagnosis and treatment of internal diseases and general health conditions.')
    elif not medicine.is_active:
        medicine.is_active = True
        medicine.save(update_fields=['is_active'])

    doctors = Doctor.objects.filter(user__deleted_at__isnull=True)
    amr = doctors.filter(user__first_name__iexact='Amr', user__last_name__iexact='Abd Elkader')
    if amr.count() == 1:
        User.objects.filter(pk=amr.get().pk).update(department=medicine.name)
        amr.update(specialty=medicine)

    for doctor in doctors:
        windows = Schedule.objects.filter(doctor=doctor)
        if not windows.exists():
            Schedule.objects.bulk_create([
                Schedule(doctor=doctor, weekday=day, start_time=dt.time(9), end_time=dt.time(22))
                for day in (5, 6, 0, 1, 2, 3)
            ])
        else:
            # Keep doctors' days off, split shifts, custom hours, and disabled windows.
            for window in windows.filter(is_active=True, start_time=dt.time(9), end_time=dt.time(14)):
                if not windows.filter(weekday=window.weekday).exclude(pk=window.pk).exists():
                    window.end_time = dt.time(22)
                    window.save(update_fields=['end_time'])


class Migration(migrations.Migration):
    dependencies = [
        ('core', '0003_contactmessage'),
        ('accounts', '0007_user_preferences_user_profile_photo'),
        ('specialties', '0002_alter_specialty_name'),
        ('schedules', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(update_clinic, migrations.RunPython.noop),
    ]
