"""
Reports configuration for Student Transcript Generation Software.
"""

from django.apps import AppConfig


class ReportsConfig(AppConfig):
    name = 'reports'
    verbose_name = 'Reports'

    def ready(self):
        """Import signals when the app is ready."""
        import reports.signals  # noqa: F401