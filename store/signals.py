"""Keep real staff-profile records available as authentication accounts change."""
from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import AdminProfile, Profile


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def sync_admin_account(sender, instance, raw=False, **kwargs):
    if raw or not instance.is_staff:
        return
    # A blank name is valid for a login without a supplied full name.
    AdminProfile.objects.update_or_create(user=instance, defaults={"name": instance.get_full_name()[:120]})


@receiver(post_save, sender=Profile)
def sync_admin_contact(sender, instance, raw=False, **kwargs):
    if raw or not instance.user.is_staff:
        return
    AdminProfile.objects.update_or_create(user=instance.user, defaults={
        "name": instance.name or instance.user.get_full_name()[:120],
        "gender": instance.gender, "phone": instance.phone, "address": instance.address,
    })
