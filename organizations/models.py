from django.conf import settings
from django.db import models


class OrganizationType(models.TextChoices):
    MERCHANT = "MERCHANT", "Commerce"
    CHARITY = "CHARITY", "Association"


class OrganizationStatus(models.TextChoices):
    PENDING = "PENDING", "En attente"
    APPROVED = "APPROVED", "Validée"
    REJECTED = "REJECTED", "Refusée"
    SUSPENDED = "SUSPENDED", "Suspendue"


class ColdTransport(models.TextChoices):
    """Équipement d'une association pour transporter des produits froids."""

    NONE = "NONE", "Aucun équipement"
    ISOTHERMAL = "ISOTHERMAL", "Sac ou glacière isotherme, avec plaques de froid"
    VEHICLE = "VEHICLE", "Véhicule frigorifique"


class Organization(models.Model):
    """Commerce ou association inscrit sur la plateforme."""

    type = models.CharField("type", max_length=10, choices=OrganizationType.choices)
    name = models.CharField("nom", max_length=150)
    # Vide seulement pour les structures inscrites avant l'ajout du numéro.
    registration_number = models.CharField("numéro RNA ou SIRET", max_length=14, blank=True)
    # Commerce uniquement : mention obligatoire de l'attestation de don (F-10).
    legal_form = models.CharField("forme juridique", max_length=60, blank=True)
    status = models.CharField(
        "statut", max_length=10, choices=OrganizationStatus.choices, default=OrganizationStatus.PENDING
    )
    address = models.CharField("adresse", max_length=255)
    postal_code = models.CharField("code postal", max_length=5)
    city = models.CharField("commune", max_length=100)
    department_code = models.CharField("département", max_length=3, default="91")
    phone = models.CharField("téléphone", max_length=20)
    cold_transport = models.CharField(
        "transport des produits froids", max_length=10, choices=ColdTransport.choices, default=ColdTransport.NONE
    )
    parent = models.ForeignKey(
        "self", verbose_name="structure mère", on_delete=models.PROTECT, null=True, blank=True, related_name="children"
    )
    created_at = models.DateTimeField("demandée le", auto_now_add=True)
    reviewed_at = models.DateTimeField("traitée le", null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="traitée par",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    rejection_reason = models.TextField("motif du refus", blank=True)

    class Meta:
        verbose_name = "structure"
        ordering = ["name"]
        indexes = [models.Index(fields=["status", "type"])]

    def __str__(self):
        return f"{self.name} ({self.city})"

    @property
    def is_approved(self) -> bool:
        return self.status == OrganizationStatus.APPROVED

    @property
    def siren(self) -> str:
        """Les 9 premiers chiffres du SIRET ; vide pour un RNA ou un numéro absent."""
        number = self.registration_number
        return number[:9] if len(number) == 14 and number.isdigit() else ""
