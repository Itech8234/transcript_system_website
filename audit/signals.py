"""
Audit signals - audit log creation hooks.
"""

from django.db.models.signals import post_save
from django.dispatch import receiver
from accounts.models import Account


@receiver(post_save, sender=Account)
def log_user_activity(sender, instance, created, **kwargs):
    """Log user activity on account creation/modification."""
    if created:
        pass  # Activity logging will be done via explicit signals