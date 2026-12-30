from django.conf import settings
from django.db import models
from django.utils import timezone

from lots.models import FoodCategory, QuantityUnit


class CertificateStatus(models.TextChoices):
    ISSUED = "ISSUED", "Émise"
    CANCELLED = "CANCELLED", "Annulée"


class CertificateSequence(models.Model):
    """Dernier numéro attribué dans l'année ; la ligne est verrouillée pendant une émission (H-2)."""

    year = models.PositiveSmallIntegerField(primary_key=True)
    last_value = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "compteur d'attestations"

    def __str__(self):
        return f"{self.year} : {self.last_value}"


class DonationCertificate(models.Model):
    """Attestation de don numérotée d'un commerce sur une période (F-10)."""

    number = models.CharField("numéro", max_length=20, unique=True)
    merchant = models.ForeignKey("organizations.Organization", on_delete=models.PROTECT, related_name="certificates")
    period_start = models.DateField()
    period_end = models.DateField()
    status = models.CharField(max_length=10, choices=CertificateStatus.choices, default=CertificateStatus.ISSUED)
    issued_at = models.DateTimeField(default=timezone.now)
    issued_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    total_value_cents = models.PositiveIntegerField()
    total_weight_kg = models.DecimalField(max_digits=10, decimal_places=3)
    # Le PDF émis fait foi : il est archivé tel quel, avec son empreinte, et n'est jamais régénéré.
    pdf = models.BinaryField(default=bytes)
    pdf_sha256 = models.CharField(max_length=64, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    cancellation_reason = models.TextField("motif de l'annulation", blank=True)
    replaced_by = models.ForeignKey("self", on_delete=models.PROTECT, null=True, blank=True, related_name="replaces")

    class Meta:
        verbose_name = "attestation de don"
        ordering = ["-issued_at", "-pk"]

    def __str__(self):
        return self.number

    @property
    def total_value_euros(self):
        return self.total_value_cents / 100


class CertificateLot(models.Model):
    """Copie figée d'un lot repris dans une attestation."""

    certificate = models.ForeignKey(DonationCertificate, on_delete=models.PROTECT, related_name="lines")
    lot = models.ForeignKey("lots.Lot", on_delete=models.PROTECT, related_name="certificate_lines")
    category = models.CharField(max_length=20, choices=FoodCategory.choices)
    description = models.CharField(max_length=200)
    quantity = models.PositiveIntegerField()
    unit = models.CharField(max_length=10, choices=QuantityUnit.choices)
    collected_at = models.DateTimeField()
    weight_kg = models.DecimalField(max_digits=8, decimal_places=3)
    value_cents = models.PositiveIntegerField()

    class Meta:
        verbose_name = "lot attesté"
        ordering = ["collected_at", "pk"]

    def __str__(self):
        return f"{self.certificate_id} / lot {self.lot_id}"

    @property
    def value_euros(self):
        return self.value_cents / 100

    @property
    def quantity_label(self) -> str:
        return f"{self.quantity} {self.get_unit_display().replace('(s)', 's' if self.quantity > 1 else '')}"
