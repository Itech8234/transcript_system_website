"""
Student configuration for Student Transcript Generation Software.
"""

from django.apps import AppConfig


class StudentsConfig(AppConfig):
    name = 'students'
    verbose_name = 'Students'

    def ready(self):
        """Import signals when the app is ready."""
        import students.signals  # noqa: F401