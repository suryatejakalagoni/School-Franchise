from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.models import User
from .models import UserProfile, ROLE_STUDENT


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    """Safety net: create a UserProfile when a User is created.
    Role defaults to STUDENT; set it explicitly after creation."""
    if created:
        UserProfile.objects.get_or_create(
            user=instance,
            defaults={'role': ROLE_STUDENT},
        )


# Student and Staff records are NOT auto-created here. They require a campus
# assignment, which must be done explicitly by the seeder or admin_create_user
# view. This avoids the v1 signal-chain-syncing-campus dance.
