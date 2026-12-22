from django.apps import AppConfig


class AccountsConfig(AppConfig):
    name = 'accounts'

    def ready(self):
        from django.db.models.signals import post_save

        from .models import PatientProfile, User

        def ensure_patient_profile(sender, instance, created, **kwargs):
            # Patients created from the Django admin still get their profile row.
            if instance.role == User.Role.PATIENT:
                PatientProfile.objects.get_or_create(user=instance)

        post_save.connect(ensure_patient_profile, sender=User, weak=False,
                          dispatch_uid='accounts_ensure_patient_profile')
