"""
Enrollment configuration for Student Transcript Generation Software.
"""

from django.apps import AppConfig


class EnrollmentsConfig(AppConfig):
    name = 'enrollments'
    verbose_name = 'Enrollments'

    def ready(self):
        """Import signals when the app is ready."""
        import enrollments.signals  # noqa: F401