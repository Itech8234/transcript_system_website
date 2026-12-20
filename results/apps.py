"""
Results configuration for Student Transcript Generation Software.
"""

from django.apps import AppConfig


class ResultsConfig(AppConfig):
    name = 'results'
    verbose_name = 'Results'

    def ready(self):
        """Import signals when the app is ready."""
        import results.signals  # noqa: F401