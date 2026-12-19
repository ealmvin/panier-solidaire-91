"""Envoi des notifications (P3 : interface Notifier, remplaçable sans toucher au métier).

Itération 1 : envoi synchrone par e-mail. La file de tâches PostgreSQL prévue en P3
arrive avec F-14 ; seules les vues appellent ce module, jamais les modèles.
"""

from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string


class Notifier:
    def send(self, recipients: list[str], subject: str, template: str, context: dict) -> int:
        recipients = [r for r in recipients if r]
        if not recipients:
            return 0
        body = render_to_string(template, context)
        return send_mail(
            subject=f"[Panier Solidaire 91] {subject}",
            message=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=recipients,
        )


notifier = Notifier()
