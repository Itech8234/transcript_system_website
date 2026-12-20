"""
Admin configuration for Student Transcript Generation Software.
"""

from django.contrib import admin
from django.contrib import messages
from import_export.admin import ImportExportModelAdmin, ImportExportAdminMixin

from .models import (
    # Core models
    DashboardStatistics, RecentActivity, InstitutionInfo, InstitutionBranding, SystemSettings,
    # Accounts models
    Account, UserRole, StudentAccount, StaffAccount, PasswordResetToken,
    # Academic models
    AcademicLevel, Faculty, Department, ProgrammeType, Programme,
    AcademicSession, Semester,
    # Course models
    Course, CourseType,
    # Enrollment models
    Enrollment, EnrollmentStatus,
    # Result models
    Result, ResultStatus, GradePointConfig,
    # Student models
    StudentProfile, StudentStatus, Gender, StudentHistory, EmergencyContact,
    # Transcript models
    TranscriptRequest, TranscriptRequestStatus, TranscriptRequestPurpose,
    TranscriptTemplate, TranscriptIssuance, TranscriptVerification,
    # Report models
    Report, ReportExportFormat, ReportFilter, DashboardWidget,
)


# Admin site configuration
admin.site.site_header = 'Student Transcript Generation System'
admin.site.site_title = 'Student Transcript System'
admin.site.index_title = 'Welcome to the Student Transcript Generation System'


@admin.register(InstitutionInfo)
class InstitutionInfoAdmin(ImportExportModelAdmin):
    """Admin interface for Institution Info."""
    list_display = ['name', 'established_year', 'created_at']
    search_fields = ['name', 'address', 'email']
    fieldsets = (
        (None, {'fields': ('name', 'address', 'phone', 'email', 'website', 'logo')}),
        ('Timestamps', {'fields': ('created_at', 'updated_at'), 'classes': ('collapse',)}),
    )


@admin.register(InstitutionBranding)
class InstitutionBrandingAdmin(ImportExportModelAdmin):
    """Admin interface for Institution Branding."""
    list_display = ['institution', 'primary_color', 'secondary_color', 'accent_color']
    search_fields = ['institution__name']


@admin.register(SystemSettings)
class SystemSettingsAdmin(ImportExportModelAdmin):
    """Admin interface for System Settings."""
    list_display = ['key', 'value', 'updated_by', 'updated_at']
    search_fields = ['key', 'value']


@admin.register(DashboardStatistics)
class DashboardStatisticsAdmin(ImportExportModelAdmin):
    """Admin interface for Dashboard Statistics."""
    list_display = ['date_recorded', 'total_students', 'total_academic_staff', 'total_courses']
    search_fields = ['id']


@admin.register(RecentActivity)
class RecentActivityAdmin(ImportExportModelAdmin):
    """Admin interface for Recent Activity."""
    list_display = ['user', 'action', 'entity_type', 'timestamp']
    list_filter = ['timestamp']
    search_fields = ['action', 'entity_type']


@admin.register(Account)
class AccountAdmin(ImportExportModelAdmin):
    """Admin interface for Account (Custom User)."""
    list_display = ['email', 'first_name', 'last_name', 'role', 'matriculation_number', 'is_active_status']
    list_filter = ['role', 'is_active_status']
    search_fields = ['email', 'first_name', 'last_name', 'matriculation_number']
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Personal Information', {
            'fields': ('first_name', 'last_name', 'matriculation_number', 'employee_id', 'gender', 'date_of_birth',
                       'profile_photo', 'is_email_verified')
        }),
        ('Role & Permissions', {
            'fields': ('role',),
            'description': 'Role-based access control',
        }),
        ('Security', {
            'fields': ('login_attempts', 'lock_until', 'last_ip_address'),
            'description': 'Login security settings',
        }),
        ('Permissions', {'fields': ('groups', 'user_permissions')}),
    )
    readonly_fields = ['login_attempts', 'lock_until', 'last_ip_address', 'date_joined', 'last_login']


@admin.register(StudentAccount)
class StudentAccountAdmin(ImportExportModelAdmin):
    """Admin interface for Student Account."""
    list_display = ['user', 'student_id', 'admission_year', 'current_session', 'current_semester']
    search_fields = ['user__email', 'student_id']


@admin.register(StaffAccount)
class StaffAccountAdmin(ImportExportModelAdmin):
    """Admin interface for Staff Account."""
    list_display = ['user', 'employee_id', 'department', 'hire_date']
    list_filter = ['department']
    search_fields = ['user__email', 'employee_id']


@admin.register(PasswordResetToken)
class PasswordResetTokenAdmin(ImportExportModelAdmin):
    """Admin interface for Password Reset Token."""
    list_display = ['user', 'token', 'created_at', 'expires_at', 'used']
    search_fields = ['user__email', 'token']


@admin.register(AcademicLevel)
class AcademicLevelAdmin(ImportExportModelAdmin):
    """Admin interface for Academic Level."""
    list_display = ['name', 'level_number', 'created_at']
    search_fields = ['name', 'level_number']


@admin.register(Faculty)
class FacultyAdmin(ImportExportModelAdmin):
    """Admin interface for Faculty."""
    list_display = ['name', 'code', 'is_active', 'created_at']
    list_filter = ['is_active']
    search_fields = ['name', 'code']


@admin.register(Department)
class DepartmentAdmin(ImportExportModelAdmin):
    """Admin interface for Department."""
    list_display = ['name', 'code', 'faculty', 'is_active']
    list_filter = ['faculty', 'is_active']
    search_fields = ['name', 'code']
    autocomplete_fields = ['faculty']


@admin.register(ProgrammeType)
class ProgrammeTypeAdmin(ImportExportModelAdmin):
    """Admin interface for Programme Type."""
    list_display = ['name', 'code']


@admin.register(Programme)
class ProgrammeAdmin(ImportExportModelAdmin):
    """Admin interface for Programme."""
    list_display = ['name', 'code', 'department', 'programme_type', 'duration_years', 'is_active']
    list_filter = ['programme_type', 'department', 'is_active']
    search_fields = ['name', 'code']
    autocomplete_fields = ['department']


@admin.register(AcademicSession)
class AcademicSessionAdmin(ImportExportModelAdmin):
    """Admin interface for Academic Session."""
    list_display = ['name', 'start_date', 'end_date', 'is_active', 'created_at']
    list_filter = ['is_active']
    search_fields = ['name']
    help_texts = {
        'is_active': 'Designate as the current active session',
    }


@admin.register(Semester)
class SemesterAdmin(ImportExportModelAdmin):
    """Admin interface for Semester."""
    list_display = ['name', 'session', 'ordinal', 'start_date', 'end_date', 'is_active']
    list_filter = ['is_active', 'session']
    search_fields = ['name', 'session']
    autocomplete_fields = ['session']


@admin.register(Course)
class CourseAdmin(ImportExportModelAdmin):
    """Admin interface for Course."""
    list_display = ['course_code', 'course_title', 'department', 'academic_level', 'semester', 'course_type', 'is_active']
    list_filter = ['course_type', 'department', 'academic_level', 'is_active']
    search_fields = ['course_code', 'course_title']
    autocomplete_fields = ['department', 'academic_level', 'semester']


@admin.register(Enrollment)
class EnrollmentAdmin(ImportExportModelAdmin):
    """Admin interface for Enrollment."""
    list_display = ['student', 'course', 'academic_session', 'semester', 'enrollment_status']
    list_filter = ['enrollment_status', 'academic_session', 'semester']
    search_fields = ['student__email', 'course__course_code']
    autocomplete_fields = ['student', 'course', 'academic_session', 'semester']


@admin.register(Result)
class ResultAdmin(ImportExportModelAdmin):
    """Admin interface for Result."""
    list_display = ['course', 'academic_level', 'semester', 'department', 'programme', 'result_status',
                    'continuous_assessment', 'examination', 'total_score', 'grade', 'entered_by']
    list_filter = ['result_status', 'department', 'programme', 'academic_level']
    search_fields = ['course__course_code', 'grade']
    autocomplete_fields = ['course', 'academic_level', 'semester', 'department', 'programme']


@admin.register(GradePointConfig)
class GradePointConfigAdmin(ImportExportModelAdmin):
    """Admin interface for Grade Point Configuration."""
    list_display = ['grade', 'min_score', 'max_score', 'grade_point', 'grade_remark']
    search_fields = ['grade', 'grade_remark']


@admin.register(StudentProfile)
class StudentProfileAdmin(ImportExportModelAdmin):
    """Admin interface for Student Profile."""
    list_display = ['user', 'matriculation_number', 'faculty', 'department', 'programme', 'academic_level',
                    'current_academic_session', 'current_semester', 'student_status', 'graduation_year']
    list_filter = ['student_status', 'faculty', 'department']
    search_fields = ['user__email', 'matriculation_number']
    autocomplete_fields = ['faculty', 'department', 'programme', 'academic_level',
                           'current_academic_session', 'current_semester']


@admin.register(StudentHistory)
class StudentHistoryAdmin(ImportExportModelAdmin):
    """Admin interface for Student History."""
    list_display = ['student', 'previous_status', 'new_status', 'changed_by', 'change_date']
    search_fields = ['student__user__email', 'previous_status', 'new_status']


@admin.register(EmergencyContact)
class EmergencyContactAdmin(ImportExportModelAdmin):
    """Admin interface for Emergency Contact."""
    list_display = ['student', 'contact_name', 'contact_phone', 'is_primary']
    search_fields = ['student__user__email', 'contact_name']


@admin.register(TranscriptRequest)
class TranscriptRequestAdmin(ImportExportModelAdmin):
    """Admin interface for Transcript Request."""
    list_display = ['student', 'purpose', 'status', 'request_date', 'decision_date', 'transcript_reference']
    list_filter = ['status', 'purpose', 'request_date']
    search_fields = ['student__user__email', 'transcript_reference', 'rejection_reason']
    autocomplete_fields = ['student']
    actions = ['approve_requests', 'reject_requests']

    def approve_requests(self, request, queryset):
        """Approve selected transcript requests."""
        updated = 0
        for request in queryset.filter(status='pending'):
            request.status = 'approved'
            request.save(update_fields=['status'])
            updated += 1
        self.message_user(request, f'{updated} transcript requests approved.', messages.SUCCESS)

    approve_requests.short_description = 'Approve selected transcript requests'

    def reject_requests(self, request, queryset):
        """Reject selected transcript requests."""
        updated = 0
        for request in queryset.filter(status='pending'):
            request.status = 'rejected'
            request.save(update_fields=['status'])
            updated += 1
        self.message_user(request, f'{updated} transcript requests rejected.', messages.WARNING)

    reject_requests.short_description = 'Reject selected transcript requests'


@admin.register(TranscriptRequestStatus)
class TranscriptRequestStatusAdmin(ImportExportModelAdmin):
    """Admin interface for Transcript Request Status."""
    list_display = ['status', 'description']


@admin.register(TranscriptRequestPurpose)
class TranscriptRequestPurposeAdmin(ImportExportModelAdmin):
    """Admin interface for Transcript Request Purpose."""
    list_display = ['purpose', 'description']


@admin.register(TranscriptTemplate)
class TranscriptTemplateAdmin(ImportExportModelAdmin):
    """Admin interface for Transcript Template."""
    list_display = ['name', 'institution', 'primary_color', 'secondary_color', 'is_active']
    search_fields = ['name', 'institution__name']


@admin.register(TranscriptIssuance)
class TranscriptIssuanceAdmin(ImportExportModelAdmin):
    """Admin interface for Transcript Issuance."""
    list_display = ['transcript_request', 'issued_to', 'issue_date', 'transcript_reference', 'status']
    list_filter = ['status', 'issue_date']
    search_fields = ['transcript_request__student__user__email', 'transcript_reference']


@admin.register(TranscriptVerification)
class TranscriptVerificationAdmin(ImportExportModelAdmin):
    """Admin interface for Transcript Verification."""
    list_display = ['transcript_issuance', 'verified_by', 'verification_date', 'verification_status']
    search_fields = ['transcript_issuance__transcript_request__student__user__email', 'verification_code']


@admin.register(Report)
class ReportAdmin(ImportExportModelAdmin):
    """Admin interface for Report."""
    list_display = ['title', 'report_type', 'generated_by', 'generation_date']
    list_filter = ['report_type', 'generation_date']
    search_fields = ['title', 'report_type']


@admin.register(ReportFilter)
class ReportFilterAdmin(ImportExportModelAdmin):
    """Admin interface for Report Filter."""
    list_display = ['name', 'report', 'filter_field', 'is_active']
    list_filter = ['is_active', 'report']
    search_fields = ['name', 'filter_field']


@admin.register(DashboardWidget)
class DashboardWidgetAdmin(ImportExportModelAdmin):
    """Admin interface for Dashboard Widget."""
    list_display = ['name', 'widget_type', 'position', 'size', 'is_visible', 'order']
    list_filter = ['widget_type', 'is_visible']
    search_fields = ['name', 'widget_type']