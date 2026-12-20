"""
Student signals - student profile creation and status management.
"""

from django.db.models.signals import post_save
from django.dispatch import receiver
from accounts.models import Account, StudentAccount
from .models import StudentProfile, StudentHistory, EmergencyContact


@receiver(post_save, sender=Account)
def create_student_profile(sender, instance, created, **kwargs):
    """Create student profile when a new Account is created with student role."""
    if created and instance.role == 'student':
        # Create StudentAccount if not exists
        student_account, _ = StudentAccount.objects.get_or_create(
            user=instance,
            defaults={'student_id': '', 'admission_year': 2024}
        )
        # Create StudentProfile if not exists
        profile, _ = StudentProfile.objects.get_or_create(
            user=instance,
            student_account=student_account,
            defaults={
                'matriculation_number': '',
                'faculty': None,
                'department': None,
                'programme': None,
                'academic_level': None,
                'admission_year': 2024,
                'student_status': 'active',
            }
        )


@receiver(post_save, sender=StudentAccount)
def create_student_profile_on_account_save(sender, instance, created, **kwargs):
    """Create StudentProfile when StudentAccount is created."""
    if created:
        profile, _ = StudentProfile.objects.get_or_create(
            user=instance.user,
            student_account=instance,
            defaults={
                'matriculation_number': instance.student_id or '',
                'faculty': None,
                'department': None,
                'programme': None,
                'academic_level': None,
                'admission_year': instance.admission_year,
                'student_status': 'active',
            }
        )