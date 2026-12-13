"""Keep real staff-profile records available as authentication accounts change."""
from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from .models import AdminProfile, Profile


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def sync_admin_account(sender, instance, raw=False, **kwargs):
    if raw or not instance.is_staff:
        return
    name = instance.get_full_name()[:120]
    if AdminProfile.objects.filter(user=instance).update(name=name, updated_at=timezone.now()):
        return
    # Carry contact details over when a customer or applicant first becomes staff.
    # After that, staff contact fields are edited on AdminProfile itself.
    profile = Profile.objects.filter(user=instance).first()
    defaults = {"name": name}
    if profile:
        defaults.update(gender=profile.gender, phone=profile.phone, address=profile.address)
    AdminProfile.objects.get_or_create(user=instance, defaults=defaults)
