"""
Transcripts application models - Transcript requests, records, templates, and generation.
"""

from django.db import models
from accounts.models import Account
from students.models import StudentProfile
from academics.models import AcademicSession, Semester, Faculty, Department, Programme, AcademicLevel
from courses.models import Course
from results.models import Result, ResultStatus, GradePointConfig
from core.models import InstitutionInfo, DashboardStatistics, RecentActivity, InstitutionBranding, SystemSettings


class TranscriptRequestStatus(models.TextChoices):
    """Transcript request status options."""
    PENDING = 'pending', 'Pending'
    UNDER_REVIEW = 'under_review', 'Under Review'
    APPROVED = 'approved', 'Approved'
    REJECTED = 'rejected', 'Rejected'
    PROCESSING = 'processing', 'Processing'
    COMPLETED = 'completed', 'Completed'


class TranscriptRequestPurpose(models.TextChoices):
    """Transcript request purpose options."""
    GRADUATION = 'graduation', 'Graduation'
    TRANSFER = 'transfer', 'Transfer'
    EMPLOYMENT = 'employment', 'Employment'
    POSTGRADUATE = 'postgraduate', 'Postgraduate Studies'
    SCHOLARSHIP = 'scholarship', 'Scholarship'
    PERSONAL = 'personal', 'Personal Copy'
    OTHER = 'other', 'Other'


class TranscriptRequest(models.Model):
    """Transcript request submitted by a student."""
    student = models.ForeignKey(
        Account,
        on_delete=models.CASCADE,
        related_name='transcript_requests',
    )
    purpose = models.CharField(
        max_length=20,
        choices=TranscriptRequestPurpose.choices,
        default=TranscriptRequestPurpose.PERSONAL,
    )
    destination = models.CharField(
        max_length=300,
        blank=True,
        help_text='Recipient institution or organization',
    )
    recipient_details = models.TextField(
        blank=True,
        help_text='Specific recipient information',
    )
    reason = models.CharField(
        max_length=300,
        blank=True,
        help_text='Request reason',
    )
    request_date = models.DateTimeField(auto_now_add=True)
    requested_by = models.ForeignKey(
        Account,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='requested_transcripts',
    )
    decision_date = models.DateTimeField(blank=True, null=True)
    processed_by = models.ForeignKey(
        Account,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='processed_transcripts',
    )
    status = models.CharField(
        max_length=20,
        choices=TranscriptRequestStatus.choices,
        default=TranscriptRequestStatus.PENDING,
    )
    rejection_reason = models.TextField(blank=True)
    transcript_reference = models.CharField(
        max_length=50,
        unique=True,
        blank=True,
        null=True,
        help_text='Unique transcript reference number',
    )
    pdf_file = models.FileField(
        upload_to='transcripts/pdfs/',
        blank=True,
        null=True,
    )
    pdf_generated_at = models.DateTimeField(blank=True, null=True)
    download_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'transcripts_transcriptrequest'
        verbose_name = 'Transcript Request'
        verbose_name_plural = 'Transcript Requests'
        ordering = ['-request_date']

    def __str__(self):
        return f'Transcript request {self.transcript_reference or self.pk} - {self.student.get_full_name()}'

    @property
    def is_pending(self):
        return self.status == self.TranscriptRequestStatus.PENDING

    @property
    def is_under_review(self):
        return self.status == self.TranscriptRequestStatus.UNDER_REVIEW

    @property
    def is_approved(self):
        return self.status == self.TranscriptRequestStatus.APPROVED

    @property
    def is_rejected(self):
        return self.status == self.TranscriptRequestStatus.REJECTED

    @property
    def is_completed(self):
        return self.status == self.TranscriptRequestStatus.COMPLETED

    @property
    def can_be_downloaded(self):
        return self.status == self.TranscriptRequestStatus.COMPLETED and self.pdf_file


class TranscriptTemplate(models.Model):
    """Transcript template configuration for the institution."""
    name = models.CharField(max_length=200)
    description = models.CharField(max_length=300, blank=True)
    institution = models.OneToOneField(
        InstitutionInfo,
        on_delete=models.CASCADE,
        related_name='transcript_template',
    )
    template_data = models.TextField(
        help_text='HTML template template for transcript generation',
        blank=True,
    )
    primary_color = models.CharField(max_length=20, default='#2c3e50')
    secondary_color = models.CharField(max_length=20, default='#34495e')
    accent_color = models.CharField(max_length=20, default='#3498db')
    font_family = models.CharField(max_length=50, default='Roboto')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'transcripts_transcripttemplate'
        verbose_name = 'Transcript Template'
        verbose_name_plural = 'Transcript Templates'

    def __str__(self):
        return f'{self.institution.name} - {self.name}'


class TranscriptIssuance(models.Model):
    """Record of transcript issuance for audit and history."""
    transcript_request = models.OneToOneField(
        TranscriptRequest,
        on_delete=models.CASCADE,
        related_name='issuance_record',
    )
    issued_to = models.ForeignKey(
        Account,
        on_delete=models.CASCADE,
        related_name='received_transcripts',
    )
    issued_by = models.ForeignKey(
        Account,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='issued_transcripts',
    )
    issue_date = models.DateTimeField(auto_now_add=True)
    transcript_reference = models.CharField(max_length=50, unique=True)
    pdf_file = models.FileField(
        upload_to='transcripts/issued/',
        blank=True,
        null=True,
    )
    status = models.CharField(max_length=20, default='issued')
    reissue_count = models.PositiveIntegerField(default=0)
    original_reference = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        help_text='Original transcript reference if reissued',
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'transcripts_transcriptissuance'
        verbose_name = 'Transcript Issuance'
        verbose_name_plural = 'Transcript Issuances'

    def __str__(self):
        return f'Transcript issued {self.issue_date.strftime("%Y-%m-%d")} - Ref: {self.transcript_reference}'


class TranscriptVerification(models.Model):
    """Verification record for transcript authenticity."""
    transcript_issuance = models.OneToOneField(
        TranscriptIssuance,
        on_delete=models.CASCADE,
        related_name='verification',
    )
    verified_by = models.ForeignKey(
        Account,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='verified_transcripts',
    )
    verification_date = models.DateTimeField(auto_now_add=True)
    verification_status = models.BooleanField(default=True)
    verification_code = models.CharField(max_length=20, unique=True)
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    notes = models.TextField(blank=True)

    class Meta:
        db_table = 'transcripts_verification'
        verbose_name = 'Transcript Verification'
        verbose_name_plural = 'Transcript Verifications'

    def __str__(self):
        return f'Verification {self.verification_code} - {self.verification_date.strftime("%Y-%m-%d")}'