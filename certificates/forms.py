"""F-10 : choix du commerce et de la période, annulation."""

from django import forms
from django.utils import timezone

from organizations.models import Organization, OrganizationStatus, OrganizationType


def _date_widget():
    return forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


class CertificateForm(forms.Form):
    merchant = forms.ModelChoiceField(
        label="Commerce",
        # Un commerce suspendu a droit à l'attestation de ses dons passés.
        queryset=Organization.objects.filter(
            type=OrganizationType.MERCHANT, status__in=[OrganizationStatus.APPROVED, OrganizationStatus.SUSPENDED]
        ),
        empty_label="Choisir un commerce",
    )
    period_start = forms.DateField(label="Du", widget=_date_widget())
    period_end = forms.DateField(
        label="Au",
        widget=_date_widget(),
        help_text="La période doit tenir dans un seul exercice comptable du commerce.",
    )

    def clean(self):
        data = super().clean()
        start, end = data.get("period_start"), data.get("period_end")
        if start and end:
            if end < start:
                self.add_error("period_end", "La fin de la période doit être après son début.")
            elif end > timezone.localdate():
                self.add_error("period_end", "La période ne peut pas finir après aujourd'hui.")
            elif (end.year - start.year) * 12 + end.month - start.month - (end.day < start.day) >= 12:
                self.add_error("period_end", "La période ne peut pas dépasser 12 mois, durée d'un exercice.")
        return data


class CancelForm(forms.Form):
    reason = forms.CharField(
        label="Motif de l'annulation",
        widget=forms.Textarea(attrs={"rows": 3}),
        error_messages={"required": "Indiquez le motif de l'annulation."},
    )
