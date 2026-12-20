"""
Enrollment signals - enrollment creation and status management.
"""

from django.db.models.signals import post_save
from django.dispatch import receiver
from accounts.models import Account
from .models import Enrollment


@receiver(post_save, sender=Account)
def create_initial_enrollments(sender, instance, created, **kwargs):
    """Initialize enrollments for new students based on their programme."""
    if created and instance.role == 'student':
        # This will be expanded later to auto-enroll students in required courses
        pass