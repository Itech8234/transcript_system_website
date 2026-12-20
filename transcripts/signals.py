"""
Transcript signals - transcript request workflow and generation.
"""

from django.db.models.signals import post_save
from django.dispatch import receiver
from accounts.models import Account
from transcripts.models import TranscriptRequest, TranscriptTemplate, TranscriptIssuance, TranscriptVerification


@receiver(post_save, sender=Account)
def create_default_transcript_template(sender, instance, created, **kwargs):
    """Create default transcript template when super admin is created."""
    if created and instance.is_super_admin:
        # Create or get institution info
        from core.models import InstitutionInfo
        institution, created = InstitutionInfo.objects.get_or_create(
            name='Student Transcript System',
            defaults={
                'name': 'Student Transcript System',
                'address': '',
                'phone': '',
                'email': '',
                'website': '',
            }
        )
        # Create template if not exists
        template, _ = TranscriptTemplate.objects.get_or_create(
            institution=institution,
            defaults={
                'name': 'Standard Transcript',
                'template_data': '',
                'primary_color': '#2c3e50',
                'secondary_color': '#34495e',
                'accent_color': '#3498db',
            }
        )


@receiver(post_save, sender=TranscriptRequest)
def update_transcript_request_status(sender, instance, created, **kwargs):
    """Update transcript request status based on workflow."""
    if created:
        # New requests start as pending
        pass