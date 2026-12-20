"""
Account signals - user profile creation and role-based hooks.
"""

from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Account, StudentAccount, StaffAccount


@receiver(post_save, sender=Account)
def create_user_profile(sender, instance, created, **kwargs):
    """Create related profile models when a new Account is created."""
    if created:
        from .models import UserRole
        if instance.role == UserRole.STUDENT:
            # Use username-based student ID to ensure uniqueness
            student_id = instance.username[:8].upper() + str(Account.objects.count() + 1)
            StudentAccount.objects.get_or_create(
                user=instance,
                defaults={'student_id': student_id, 'admission_year': 2024}
            )
        elif instance.role == UserRole.ACADEMIC_STAFF:
            StaffAccount.objects.get_or_create(
                user=instance,
                defaults={'employee_id': '', 'hire_date': '2024-01-01'}
            )


@receiver(post_save, sender=Account)
def save_user_profile(sender, instance, **kwargs):
    """Save related profile models when Account is saved."""
    try:
        from .models import UserRole
        if instance.role == UserRole.STUDENT:
            instance.student_detail.save()
        elif instance.role == UserRole.ACADEMIC_STAFF:
            instance.staff_detail.save()
    except (StudentAccount.DoesNotExist, StaffAccount.DoesNotExist):
        pass