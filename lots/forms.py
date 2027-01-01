"""F-01 : déclaration d'un lot en trois écrans."""

from decimal import Decimal

from django import forms

from organizations.models import Organization, OrganizationType

from .models import ExpiryType, FoodCategory, LotStatus, QuantityUnit, StorageType

DATETIME_FORMAT = "%Y-%m-%dT%H:%M"


class LotWhatForm(forms.Form):
    """Écran 1 : quoi ?"""

    category = forms.ChoiceField(label="Nature", choices=FoodCategory.choices)
    description = forms.CharField(label="Description", max_length=200, help_text="Par exemple : pain de la veille")
    quantity = forms.IntegerField(label="Quantité", min_value=1, max_value=100000)
    unit = forms.ChoiceField(label="Unité", choices=QuantityUnit.choices)
    weight_kg = forms.DecimalField(
        label="Poids estimé (kg)", min_value=Decimal("0.001"), max_digits=8, decimal_places=3
    )
    declared_value = forms.DecimalField(
        label="Valeur déclarée (€)",
        min_value=Decimal("0"),
        max_digits=9,
        decimal_places=2,
        help_text="Coût de revient des produits (hors marge), et non leur prix de vente. "
        "Cette valeur est reprise dans l'attestation de don.",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("quantity", "weight_kg", "declared_value"):
            self.fields[name].widget.attrs["inputmode"] = "decimal"
        self.fields["weight_kg"].widget.attrs["step"] = "0.001"
        self.fields["declared_value"].widget.attrs["step"] = "0.01"


class LotStorageForm(forms.Form):
    """Écran 2 : conservation et date limite."""

    storage_type = forms.ChoiceField(label="Conservation", choices=StorageType.choices, widget=forms.RadioSelect)
    expiry_type = forms.ChoiceField(label="Type de date", choices=ExpiryType.choices, widget=forms.RadioSelect)
    expiry_date = forms.DateField(
        label="Date limite", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
    )


class LotPickupForm(forms.Form):
    """Écran 3 : créneau de retrait."""

    pickup_start = forms.DateTimeField(
        label="Début du retrait",
        input_formats=[DATETIME_FORMAT],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format=DATETIME_FORMAT),
    )
    pickup_end = forms.DateTimeField(
        label="Fin du retrait",
        input_formats=[DATETIME_FORMAT],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format=DATETIME_FORMAT),
    )


class CollectForm(forms.Form):
    """F-06 : poids réel constaté à l'enlèvement."""

    # localize : la virgule française et le point sont acceptés, quel que soit le clavier du téléphone.
    collected_weight_kg = forms.DecimalField(
        label="Poids réel (kg)",
        min_value=Decimal("0.001"),
        max_digits=8,
        decimal_places=3,
        localize=True,
        widget=forms.TextInput(attrs={"inputmode": "decimal", "autocomplete": "off"}),
        help_text="Prérempli avec le poids estimé par le commerce : corrigez-le si besoin.",
    )


class ConfirmValueForm(forms.Form):
    """F-10 : valeur confirmée par le commerce après un écart de poids."""

    value = forms.DecimalField(
        label="Valeur à attester (€)",
        min_value=Decimal("0"),
        max_digits=9,
        decimal_places=2,
        localize=True,
        widget=forms.TextInput(attrs={"inputmode": "decimal", "autocomplete": "off"}),
        help_text="Coût de revient des produits (hors marge), et non leur prix de vente.",
    )


class LotFilterForm(forms.Form):
    """F-09 : filtres du suivi de la coordination, tous facultatifs."""

    status = forms.ChoiceField(label="Statut", choices=[("", "Tous"), *LotStatus.choices], required=False)
    merchant = forms.ModelChoiceField(
        label="Commerce",
        queryset=Organization.objects.filter(type=OrganizationType.MERCHANT),
        empty_label="Tous",
        required=False,
    )
    charity = forms.ModelChoiceField(
        label="Association",
        queryset=Organization.objects.filter(type=OrganizationType.CHARITY),
        empty_label="Toutes",
        required=False,
    )
    date_from = forms.DateField(
        label="Retrait à partir du", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"), required=False
    )
    date_to = forms.DateField(
        label="Retrait jusqu'au", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"), required=False
    )

    def clean(self):
        data = super().clean()
        if data.get("date_from") and data.get("date_to") and data["date_to"] < data["date_from"]:
            self.add_error("date_to", "La fin de la période doit être après son début.")
        return data


STEPS = {1: LotWhatForm, 2: LotStorageForm, 3: LotPickupForm}
STEP_TITLES = {1: "Quoi ?", 2: "Conservation", 3: "Retrait"}
