"""
Audit application models - Audit logging system for tracking all important actions.
"""

from django.db import models
from accounts.models import Account


class AuditLog(models.Model):
    """Audit log for tracking all important system actions."""
    ACTION_TYPES = [
        ('login', 'Login'),
        ('logout', 'Logout'),
        ('failed_login', 'Failed Login'),
        ('user_create', 'User Creation'),
        ('user_modify', 'User Modification'),
        ('user_deactivate', 'User Deactivation'),
        ('student_create', 'Student Creation'),
        ('student_modify', 'Student Modification'),
        ('course_create', 'Course Creation'),
        ('course_modify', 'Course Modification'),
        ('result_entry', 'Result Entry'),
        ('result_modify', 'Result Modification'),
        ('result_submit', 'Result Submission'),
        ('result_approve', 'Result Approval'),
        ('result_publish', 'Result Publication'),
        ('transcript_request', 'Transcript Request'),
        ('transcript_approve', 'Transcript Approval'),
        ('transcript_reject', 'Transcript Rejection'),
        ('transcript_generate', 'Transcript Generation'),
        ('transcript_download', 'Transcript Download'),
        ('transcript_reissue', 'Transcript Reissue'),
        ('settings_modify', 'System Settings Modification'),
    ]

    user = models.ForeignKey(
        Account,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )
    action = models.CharField(max_length=30, choices=ACTION_TYPES)
    entity_type = models.CharField(max_length=50)
    entity_id = models.CharField(max_length=50)
    timestamp = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    description = models.TextField(blank=True)
    old_values = models.TextField(
        blank=True,
        help_text='JSON string of old values before modification',
    )
    new_values = models.TextField(
        blank=True,
        help_text='JSON string of new values after modification',
    )

    class Meta:
        db_table = 'audit_auditlog'
        verbose_name = 'Audit Log'
        verbose_name_plural = 'Audit Logs'
        ordering = ['-timestamp']

    def __str__(self):
        return f'{self.user.get_full_name() if self.user else "System"} - {self.action} - {self.entity_type} @ {self.timestamp}'


class SystemLog(models.Model):
    """System-level logs for operational monitoring."""
    level = models.CharField(max_length=20, default='INFO')  # DEBUG, INFO, WARNING, ERROR, CRITICAL
    message = models.TextField()
    module = models.CharField(max_length=100, blank=True)
    function = models.CharField(max_length=100, blank=True)
    line_number = models.PositiveIntegerField(blank=True, null=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    stack_trace = models.TextField(blank=True)
    is_resolved = models.BooleanField(default=False)
    resolved_at = models.DateTimeField(blank=True, null=True)
    resolved_by = models.ForeignKey(
        Account,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )

    class Meta:
        db_table = 'audit_systemlog'
        verbose_name = 'System Log'
        verbose_name_plural = 'System Logs'
        ordering = ['-timestamp']

    def __str__(self):
        return f'[{self.level}] {self.message} @ {self.timestamp}'