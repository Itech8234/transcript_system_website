"""
Core application models - Dashboard statistics, institution info, and system configuration.
"""

from django.db import models


class DashboardStatistics(models.Model):
    """Model to store computed dashboard statistics for real-time display."""
    date_recorded = models.DateTimeField(auto_now_add=True)
    total_students = models.PositiveIntegerField(default=0)
    total_academic_staff = models.PositiveIntegerField(default=0)
    total_courses = models.PositiveIntegerField(default=0)
    total_departments = models.PositiveIntegerField(default=0)
    total_programmes = models.PositiveIntegerField(default=0)
    total_academic_sessions = models.PositiveIntegerField(default=0)
    pending_transcript_requests = models.PositiveIntegerField(default=0)
    approved_requests = models.PositiveIntegerField(default=0)
    completed_requests = models.PositiveIntegerField(default=0)
    rejected_requests = models.PositiveIntegerField(default=0)
    results_awaiting_verification = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = 'dashboard_statistics'
        verbose_name = 'Dashboard Statistics'
        verbose_name_plural = 'Dashboard Statistics'

    def __str__(self):
        return f'Dashboard stats - {self.date_recorded.date()}'


class RecentActivity(models.Model):
    """Model to store recent activities for the dashboard sidebar."""
    id = models.AutoField(primary_key=True)
    user = models.ForeignKey(
        'accounts.Account',
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )
    action = models.CharField(max_length=200)
    entity_type = models.CharField(max_length=100)
    entity_id = models.CharField(max_length=50, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    icon = models.CharField(max_length=50, blank=True, default='fas fa-file')
    color = models.CharField(max_length=20, blank=True, default='primary')

    class Meta:
        db_table = 'recent_activity'
        verbose_name = 'Recent Activity'
        verbose_name_plural = 'Recent Activities'
        ordering = ['-timestamp']

    def __str__(self):
        return f'{self.action} - {self.timestamp}'


class InstitutionInfo(models.Model):
    """Institution configuration data."""
    name = models.CharField(max_length=200)
    address = models.TextField(blank=True)
    phone = models.CharField(max_length=50, blank=True)
    email = models.EmailField(max_length=100, blank=True)
    website = models.URLField(blank=True)
    logo = models.ImageField(
        upload_to='institution/logos/',
        blank=True,
        null=True,
    )
    established_year = models.PositiveIntegerField(
        blank=True,
        null=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'institution_info'
        verbose_name = 'Institution Info'
        verbose_name_plural = 'Institution Info'

    def __str__(self):
        return self.name


class InstitutionBranding(models.Model):
    """Institution branding and visual identity configuration."""
    institution = models.OneToOneField(
        InstitutionInfo,
        on_delete=models.CASCADE,
    )
    primary_color = models.CharField(max_length=20, default='#2c3e50')
    secondary_color = models.CharField(max_length=20, default='#34495e')
    accent_color = models.CharField(max_length=20, default='#3498db')
    font_family = models.CharField(max_length=50, default='Roboto')
    logo_version = models.CharField(max_length=20, default='v1')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'institution_branding'
        verbose_name = 'Institution Branding'
        verbose_name_plural = 'Institution Branding'

    def __str__(self):
        return f'{self.institution.name} branding'


class SystemSettings(models.Model):
    """System-wide configurable settings."""
    key = models.CharField(max_length=100, unique=True)
    value = models.TextField()
    description = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        'accounts.Account',
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )

    class Meta:
        db_table = 'system_settings'
        verbose_name = 'System Setting'
        verbose_name_plural = 'System Settings'

    def __str__(self):
        return f'{self.key}: {self.value}'