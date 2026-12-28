import re

from django import forms
from django.contrib.auth import password_validation
from django.core.validators import RegexValidator

from accounts.models import User

from .models import ColdTransport, Organization, OrganizationType

postal_code_validator = RegexValidator(r"^\d{5}$", "Le code postal compte 5 chiffres.")
phone_validator = RegexValidator(
    r"^(\+33\s?|0)[1-9](\s?\d{2}){4}$", "Saisissez un numéro français, par exemple 01 60 12 34 56."
)
SIRET_PATTERN = re.compile(r"\d{14}", re.ASCII)
# W puis 9 caractères ; en Corse, le département s'écrit 2A ou 2B.
RNA_PATTERN = re.compile(r"W\d[\dAB]\d{7}", re.ASCII)


class RegistrationForm(forms.ModelForm):
    """F-13 : demande d'inscription d'une structure par un visiteur."""

    type = forms.ChoiceField(label="Vous êtes", choices=OrganizationType.choices, widget=forms.RadioSelect)
    registration_number = forms.CharField(
        label="Numéro RNA ou SIRET",
        max_length=30,
        help_text="Commerce : SIRET (14 chiffres). Association : RNA (W suivi de 9 chiffres) ou SIRET.",
        error_messages={"required": "Indiquez votre numéro : la coordination s'en sert pour vérifier votre structure."},
    )
    cold_transport = forms.ChoiceField(
        label="Comment transportez-vous les produits froids ?",
        choices=ColdTransport.choices,
        required=False,
        widget=forms.RadioSelect,
        help_text="Associations uniquement. Votre réponse détermine les lots qui vous sont proposés.",
    )
    first_name = forms.CharField(label="Prénom", max_length=150)
    last_name = forms.CharField(label="Nom", max_length=150)
    email = forms.EmailField(label="Adresse e-mail", help_text="Elle servira d'identifiant de connexion.")
    password1 = forms.CharField(
        label="Mot de passe",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text="10 caractères au moins.",
    )
    password2 = forms.CharField(
        label="Confirmation du mot de passe",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    consent = forms.BooleanField(
        label="J'accepte que mes coordonnées professionnelles soient utilisées pour organiser les dons.",
    )

    class Meta:
        model = Organization
        fields = ["type", "name", "registration_number", "address", "postal_code", "city", "phone", "cold_transport"]
        labels = {"name": "Nom du commerce ou de l'association"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Pas de réponse précochée : l'association doit choisir elle-même.
        self.initial.pop("cold_transport", None)
        self.fields["postal_code"].validators.append(postal_code_validator)
        self.fields["phone"].validators.append(phone_validator)
        self.fields["email"].widget.attrs["autocomplete"] = "email"
        self.fields["postal_code"].widget.attrs.update(inputmode="numeric", autocomplete="postal-code")
        self.fields["phone"].widget.attrs.update(type="tel", autocomplete="tel")

    def clean_registration_number(self):
        """Contrôle le format seulement : la coordination vérifie que la structure existe."""
        number = re.sub(r"[\s.\-]", "", self.cleaned_data["registration_number"]).upper()
        if SIRET_PATTERN.fullmatch(number):
            return number
        if self.cleaned_data.get("type") == OrganizationType.MERCHANT:
            raise forms.ValidationError("Le SIRET d'un commerce compte 14 chiffres.")
        if not RNA_PATTERN.fullmatch(number):
            raise forms.ValidationError("Saisissez un RNA (W suivi de 9 chiffres) ou un SIRET (14 chiffres).")
        return number

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Un compte existe déjà avec cette adresse e-mail.")
        return email

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("type") == OrganizationType.CHARITY and cleaned.get("cold_transport") == "":
            self.add_error("cold_transport", "Indiquez comment vous transportez les produits froids.")
        p1, p2 = cleaned.get("password1"), cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Les deux mots de passe ne correspondent pas.")
        elif p1:
            candidate = User(email=cleaned.get("email", ""), first_name=cleaned.get("first_name", ""))
            try:
                password_validation.validate_password(p1, candidate)
            except forms.ValidationError as error:
                self.add_error("password1", error)
        return cleaned


class ReviewForm(forms.Form):
    """F-08 : décision de la coordination sur une inscription."""

    decision = forms.ChoiceField(choices=[("approve", "Valider"), ("reject", "Refuser")])
    reason = forms.CharField(
        label="Motif du refus",
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
        help_text="Obligatoire en cas de refus ; il est communiqué à la structure.",
    )

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("decision") == "reject" and not cleaned.get("reason", "").strip():
            self.add_error("reason", "Indiquez le motif du refus.")
        return cleaned
