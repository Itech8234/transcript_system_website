"""
Reports signals - report generation and dashboard widget management.
"""

from django.db.models.signals import post_save
from django.dispatch import receiver
from accounts.models import Account


@receiver(post_save, sender=Account)
def initialize_dashboard_widgets(sender, instance, created, **kwargs):
    """Initialize dashboard widgets for new users."""
    if created:
        # Dashboard widgets will be created based on user role
        pass