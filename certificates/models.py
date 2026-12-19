from django.conf import settings
from django.db import models


class CertificateStatus(models.TextChoices):
    ISSUED = "ISSUED", "Émise"
    CANCELLED = "CANCELLED", "Annulée"


class DonationCertificate(models.Model):
    """Attestation de don numérotée d'un commerce sur une période (F-10, itération 3)."""

    number = models.CharField("numéro", max_length=20, unique=True)
    merchant = models.ForeignKey("organizations.Organization", on_delete=models.PROTECT, related_name="certificates")
    period_start = models.DateField()
    period_end = models.DateField()
    status = models.CharField(max_length=10, choices=CertificateStatus.choices, default=CertificateStatus.ISSUED)
    issued_at = models.DateTimeField(auto_now_add=True)
    issued_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    total_value_cents = models.PositiveIntegerField()
    total_weight_kg = models.DecimalField(max_digits=10, decimal_places=3)
    pdf_sha256 = models.CharField(max_length=64, blank=True)

    class Meta:
        verbose_name = "attestation de don"

    def __str__(self):
        return self.number


class CertificateLot(models.Model):
    """Copie figée d'un lot repris dans une attestation."""

    certificate = models.ForeignKey(DonationCertificate, on_delete=models.PROTECT, related_name="lines")
    lot = models.ForeignKey("lots.Lot", on_delete=models.PROTECT, related_name="certificate_lines")
    category = models.CharField(max_length=20)
    description = models.CharField(max_length=200)
    collected_at = models.DateTimeField()
    weight_kg = models.DecimalField(max_digits=8, decimal_places=3)
    value_cents = models.PositiveIntegerField()

    class Meta:
        verbose_name = "lot attesté"

    def __str__(self):
        return f"{self.certificate_id} / lot {self.lot_id}"
