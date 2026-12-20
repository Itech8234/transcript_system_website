"""
Account configuration for Student Transcript Generation Software.
"""

from django.apps import AppConfig


class AccountsConfig(AppConfig):
    name = 'accounts'
    verbose_name = 'Accounts'

    def ready(self):
        """Import signals and register hooks when the app is ready."""
        import accounts.signals  # noqa: F401