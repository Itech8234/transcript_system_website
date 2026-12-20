"""
Audit configuration for Student Transcript Generation Software.
"""

from django.apps import AppConfig


class AuditConfig(AppConfig):
    name = 'audit'
    verbose_name = 'Audit'

    def ready(self):
        """Import signals when the app is ready."""
        import audit.signals  # noqa: F401