"""
GPA Calculator configuration for Student Transcript Generation Software.
"""

from django.apps import AppConfig


class GpaCalculatorConfig(AppConfig):
    name = 'gpa_calculator'
    verbose_name = 'GPA Calculator'

    def ready(self):
        """Import services when the app is ready."""
        import gpa_calculator.services  # noqa: F401