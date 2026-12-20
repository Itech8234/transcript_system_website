"""
Transcript configuration for Student Transcript Generation Software.
"""

from django.apps import AppConfig


class TranscriptsConfig(AppConfig):
    name = 'transcripts'
    verbose_name = 'Transcripts'

    def ready(self):
        """Import signals when the app is ready."""
        import transcripts.signals  # noqa: F401