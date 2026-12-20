"""
Reports application models - Academic reports, dashboard statistics, and export functionality.
"""

from django.db import models
from accounts.models import Account
from students.models import StudentProfile
from academics.models import (
    Faculty, Department, Programme, AcademicLevel,
    AcademicSession, Semester
)
from courses.models import Course
from enrollments.models import Enrollment
from results.models import Result, GradePointConfig
from transcripts.models import TranscriptRequest, TranscriptIssuance
from core.models import DashboardStatistics, RecentActivity, InstitutionBranding, SystemSettings


class ReportType(models.TextChoices):
    """Report type options."""
    STUDENT_POPULATION = 'student_population', 'Student Population'
    STUDENTS_BY_DEPARTMENT = 'students_by_department', 'Students by Department'
    STUDENTS_BY_PROGRAMME = 'students_by_programme', 'Students by Programme'
    STUDENTS_BY_LEVEL = 'students_by_level', 'Students by Academic Level'
    STUDENTS_BY_SESSION = 'students_by_session', 'Students by Academic Session'
    STUDENTS_BY_GRADUATION = 'students_by_graduation', 'Students by Graduation Status'
    COURSE_REGISTRATION = 'course_registration', 'Course Registration'
    COURSE_ENROLLMENT = 'course_enrollment', 'Course Enrollment'
    RESULT_SUBMISSION = 'result_submission', 'Result Submission'
    RESULT_PUBLICATION = 'result_publication', 'Result Publication'
    GPA = 'gpa', 'GPA Report'
    CGPA = 'cgpa', 'CGPA Report'
    TRANSCRIPT_REQUEST = 'transcript_request', 'Transcript Request'
    PENDING_TRANSCRIPT = 'pending_transcript', 'Pending Transcript Requests'
    APPROVED_TRANSCRIPT = 'approved_transcript', 'Approved Transcript Requests'
    COMPLETED_TRANSCRIPT = 'completed_transcript', 'Completed Transcript Requests'
    REJECTED_TRANSCRIPT = 'rejected_transcript', 'Rejected Transcript Requests'
    TRANSCRIPT_ISSUANCE = 'transcript_issuance', 'Transcript Issuance History'
    STAFF_ACTIVITY = 'staff_activity', 'Staff Activity Report'
    SYSTEM_AUDIT = 'system_audit', 'System Audit Report'


class ReportExportFormat(models.TextChoices):
    """Report export format options."""
    PDF = 'pdf', 'PDF'
    EXCEL = 'excel', 'Excel'
    CSV = 'csv', 'CSV'


class Report(models.Model):
    """Report generation record."""
    title = models.CharField(max_length=200)
    report_type = models.CharField(
        max_length=30,
        choices=ReportType.choices,
    )
    description = models.TextField(blank=True)
    generated_by = models.ForeignKey(
        Account,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )
    generation_date = models.DateTimeField(auto_now_add=True)
    filters_applied = models.TextField(
        blank=True,
        help_text='JSON string of filters applied',
    )
    record_count = models.PositiveIntegerField(default=0)
    export_format = models.CharField(
        max_length=10,
        choices=ReportExportFormat.choices,
        default=ReportExportFormat.PDF,
    )
    file_path = models.CharField(max_length=500, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'reports_report'
        verbose_name = 'Report'
        verbose_name_plural = 'Reports'
        ordering = ['-generation_date']

    def __str__(self):
        return f'{self.title} - {self.get_report_type_display()}'


class ReportFilter(models.Model):
    """Report filter definitions for reusable report configurations."""
    name = models.CharField(max_length=200)
    report = models.ForeignKey(
        Report,
        on_delete=models.CASCADE,
        related_name='filters',
    )
    filter_field = models.CharField(max_length=100)
    filter_operator = models.CharField(max_length=20, default='equals')  # equals, greater_than, less_than, etc.
    filter_value = models.TextField(help_text='Filter value or JSON')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'reports_reportfilter'
        verbose_name = 'Report Filter'
        verbose_name_plural = 'Report Filters'

    def __str__(self):
        return f'{self.name} - {self.report.title}'


class DashboardWidget(models.Model):
    """Dashboard widget configuration for customizable dashboards."""
    name = models.CharField(max_length=200)
    widget_type = models.CharField(max_length=50, help_text='Type of widget (statistics, chart, table, etc.)')
    config_data = models.TextField(
        blank=True,
        help_text='JSON configuration for the widget',
    )
    position = models.CharField(max_length=50, help_text='Position on dashboard (top-left, center, etc.)')
    size = models.CharField(max_length=20, default='medium', help_text='Widget size (small, medium, large)')
    is_visible = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'reports_dashboardwidget'
        verbose_name = 'Dashboard Widget'
        verbose_name_plural = 'Dashboard Widgets'

    def __str__(self):
        return f'{self.name} - {self.widget_type}'