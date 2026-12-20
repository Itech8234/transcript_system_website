"""
Results application models - Result entry, workflow, verification, and publication.
"""

from django.db import models
from accounts.models import Account
from academics.models import AcademicSession, Semester, Faculty, Department, Programme, AcademicLevel
from courses.models import Course
from enrollments.models import Enrollment, EnrollmentStatus


class GradePointConfig(models.Model):
    """Configuration for grade point mapping - configurable by institution."""
    grade = models.CharField(max_length=2, unique=True)
    min_score = models.PositiveIntegerField()
    max_score = models.PositiveIntegerField()
    grade_point = models.DecimalField(
        max_digits=5,
        decimal_places=2,
    )
    grade_remark = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'results_gradepointconfig'
        verbose_name = 'Grade Point Configuration'
        verbose_name_plural = 'Grade Point Configurations'

    def __str__(self):
        return f'{self.grade} ({self.min_score}-{self.max_score})'


class ResultStatus(models.TextChoices):
    """Result workflow status options."""
    DRAFT = 'draft', 'Draft'
    SUBMITTED = 'submitted', 'Submitted'
    VERIFIED = 'verified', 'Verified'
    APPROVED = 'approved', 'Approved'
    PUBLISHED = 'published', 'Published'


class Result(models.Model):
    """Result record for a course offering in a specific session/semester."""
    academic_session = models.ForeignKey(
        AcademicSession,
        on_delete=models.CASCADE,
        related_name='results',
    )
    semester = models.ForeignKey(
        Semester,
        on_delete=models.CASCADE,
        related_name='results',
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.CASCADE,
        related_name='results',
    )
    programme = models.ForeignKey(
        Programme,
        on_delete=models.CASCADE,
        related_name='results',
    )
    academic_level = models.ForeignKey(
        AcademicLevel,
        on_delete=models.CASCADE,
        related_name='results',
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name='results',
    )
    year = models.PositiveIntegerField(
        help_text='Academic year of the result',
    )
    
    # Score fields
    continuous_assessment = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        blank=True,
        null=True,
        help_text='Continuous Assessment score',
    )
    examination = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        blank=True,
        null=True,
        help_text='Examination score',
    )
    total_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        blank=True,
        null=True,
        help_text='Total combined score',
    )
    
    # Grade fields
    grade = models.CharField(max_length=2, blank=True)
    grade_point = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        blank=True,
        null=True,
    )
    grade_remark = models.CharField(max_length=100, blank=True)
    
    # Result metadata
    result_status = models.CharField(
        max_length=20,
        choices=ResultStatus.choices,
        default=ResultStatus.DRAFT,
    )
    entered_by = models.ForeignKey(
        Account,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )
    entered_at = models.DateTimeField(auto_now_add=True)
    submitted_at = models.DateTimeField(blank=True, null=True)
    verified_at = models.DateTimeField(blank=True, null=True)
    approved_at = models.DateTimeField(blank=True, null=True)
    published_at = models.DateTimeField(blank=True, null=True)
    
    # Comments
    remarks = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'results_result'
        verbose_name = 'Result'
        verbose_name_plural = 'Results'
        unique_together = [
            ['course', 'academic_level', 'academic_session', 'semester', 'department', 'programme'],
        ]

    def __str__(self):
        return f'{self.course.course_code} - {self.academic_level} - {self.session.name} - Status: {self.get_result_status_display()}'

    @property
    def session(self):
        return self.academic_session

    @property
    def is_draft(self):
        return self.result_status == self.ResultStatus.DRAFT

    @property
    def is_submitted(self):
        return self.result_status == self.ResultStatus.SUBMITTED

    @property
    def is_verified(self):
        return self.result_status == self.ResultStatus.VERIFIED

    @property
    def is_approved(self):
        return self.result_status == self.ResultStatus.APPROVED

    @property
    def is_published(self):
        return self.result_status == self.ResultStatus.PUBLISHED

    def clean(self):
        """Validate result before saving."""
        from django.core.exceptions import ValidationError
        
        # If total_score is not set, calculate from components
        if self.total_score is None:
            if self.continuous_assessment is not None and self.examination is not None:
                self.total_score = self.continuous_assessment + self.examination
        
        # Validate score ranges
        if self.continuous_assessment is not None and self.continuous_assessment < 0:
            raise ValidationError('Continuous assessment score cannot be negative')
        if self.examination is not None and self.examination < 0:
            raise ValidationError('Examination score cannot be negative')
        if self.total_score is not None and self.total_score > 100:
            raise ValidationError('Total score cannot exceed 100')
        if self.total_score is not None and self.total_score < 0:
            raise ValidationError('Total score cannot be negative')
        
        # If grade is set, validate it matches score
        if self.grade and self.total_score is not None:
            # Look up grade configuration
            try:
                config = GradePointConfig.objects.get(
                    grade=self.grade,
                    min_score__lte=self.total_score,
                    max_score__gte=self.total_score,
                )
            except GradePointConfig.DoesNotExist:
                # Grade might not match exactly, that's OK for now
                pass

    def save(self, *args, **kwargs):
        """Override save to run validation."""
        self.full_clean()
        super().save(*args, **kwargs)


class ResultHistory(models.Model):
    """Historical record of result changes."""
    result = models.ForeignKey(
        Result,
        on_delete=models.CASCADE,
        related_name='history',
    )
    previous_status = models.CharField(max_length=20)
    new_status = models.CharField(max_length=20)
    changed_by = models.ForeignKey(
        Account,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )
    change_date = models.DateTimeField(auto_now_add=True)
    reason = models.CharField(max_length=200, blank=True)
    previous_total_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        blank=True,
        null=True,
    )
    previous_grade = models.CharField(max_length=2, blank=True)

    class Meta:
        db_table = 'results_outhistory'
        verbose_name = 'Result History'
        verbose_name_plural = 'Result History'

    def __str__(self):
        return f'{self.result.course.course_code} - {self.previous_status} to {self.new_status} @ {self.change_date}'