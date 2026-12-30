from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class FoodCategory(models.TextChoices):
    FRUITS_VEGETABLES = "FRUITS_VEGETABLES", "Fruits et légumes"
    BAKERY = "BAKERY", "Boulangerie, viennoiserie"
    DAIRY = "DAIRY", "Produits laitiers"
    MEAT_FISH = "MEAT_FISH", "Viande, poisson"
    PREPARED_MEALS = "PREPARED_MEALS", "Plats cuisinés"
    DRY_GROCERY = "DRY_GROCERY", "Épicerie sèche"
    FROZEN_FOOD = "FROZEN_FOOD", "Surgelés"
    MIXED = "MIXED", "Mixte (palette)"


class StorageType(models.TextChoices):
    AMBIENT = "AMBIENT", "Ambiante"
    CHILLED = "CHILLED", "Réfrigérée (0 à 4 °C)"
    FROZEN = "FROZEN", "Surgelée (−18 °C)"


class ExpiryType(models.TextChoices):
    USE_BY = "USE_BY", "DLC (date limite de consommation)"
    BEST_BEFORE = "BEST_BEFORE", "DDM (date de durabilité minimale)"


class QuantityUnit(models.TextChoices):
    PIECE = "PIECE", "pièce(s)"
    BAG = "BAG", "sac(s)"
    CRATE = "CRATE", "cagette(s)"
    PORTION = "PORTION", "portion(s)"
    PALLET = "PALLET", "palette(s)"


class LotStatus(models.TextChoices):
    AVAILABLE = "AVAILABLE", "Disponible"
    RESERVED = "RESERVED", "Réservé"
    COLLECTED = "COLLECTED", "Collecté"
    NOT_COLLECTED = "NOT_COLLECTED", "Non collecté"
    EXPIRED = "EXPIRED", "Expiré"
    CANCELLED = "CANCELLED", "Annulé"


class ReservationStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "En cours"
    COMPLETED = "COMPLETED", "Collecte confirmée"
    RELEASED = "RELEASED", "Libérée"
    MISSED = "MISSED", "Manquée"


class Lot(models.Model):
    """Denrées d'une même nature, déclarées en une fois par un commerce et enlevées en une fois."""

    merchant = models.ForeignKey(
        "organizations.Organization", verbose_name="commerce", on_delete=models.PROTECT, related_name="lots"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="déclaré par", on_delete=models.PROTECT, related_name="+"
    )
    category = models.CharField("nature", max_length=20, choices=FoodCategory.choices)
    description = models.CharField("description", max_length=200)
    quantity = models.PositiveIntegerField("quantité")
    unit = models.CharField("unité", max_length=10, choices=QuantityUnit.choices, default=QuantityUnit.PIECE)
    weight_kg = models.DecimalField("poids estimé (kg)", max_digits=8, decimal_places=3)
    declared_value_cents = models.PositiveIntegerField("valeur déclarée (centimes)")
    # F-10 : valeur fixée par le commerce quand le poids collecté diffère du poids déclaré (RG-09).
    confirmed_value_cents = models.PositiveIntegerField("valeur confirmée (centimes)", null=True, blank=True)
    value_confirmed_at = models.DateTimeField("valeur confirmée le", null=True, blank=True)
    value_confirmed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="valeur confirmée par",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    storage_type = models.CharField("conservation", max_length=10, choices=StorageType.choices)
    expiry_type = models.CharField("type de date limite", max_length=12, choices=ExpiryType.choices)
    expiry_date = models.DateField("date limite")
    pickup_start = models.DateTimeField("début du créneau de retrait")
    pickup_end = models.DateTimeField("fin du créneau de retrait")
    status = models.CharField("statut", max_length=15, choices=LotStatus.choices, default=LotStatus.AVAILABLE)
    created_at = models.DateTimeField("déclaré le", auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "lot"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "pickup_end"])]
        constraints = [
            models.CheckConstraint(
                name="lot_pickup_end_after_start", condition=Q(pickup_end__gt=models.F("pickup_start"))
            ),
            models.CheckConstraint(name="lot_weight_positive", condition=Q(weight_kg__gt=0)),
        ]

    def __str__(self):
        return f"Lot {self.pk} – {self.description}"

    @property
    def is_overdue(self) -> bool:
        """Créneau terminé sans collecte : le statut final sera posé par la tâche planifiée (T-02)."""
        return self.status in (LotStatus.AVAILABLE, LotStatus.RESERVED) and self.pickup_end <= timezone.now()

    @property
    def declared_value_euros(self):
        return self.declared_value_cents / 100

    @property
    def confirmed_value_euros(self):
        return None if self.confirmed_value_cents is None else self.confirmed_value_cents / 100


class Reservation(models.Model):
    """Engagement d'une association à enlever un lot."""

    lot = models.ForeignKey(Lot, on_delete=models.PROTECT, related_name="reservations")
    charity = models.ForeignKey(
        "organizations.Organization", verbose_name="association", on_delete=models.PROTECT, related_name="reservations"
    )
    reserved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    status = models.CharField(max_length=10, choices=ReservationStatus.choices, default=ReservationStatus.ACTIVE)
    reserved_at = models.DateTimeField(auto_now_add=True)
    collected_at = models.DateTimeField(null=True, blank=True)
    collected_weight_kg = models.DecimalField(max_digits=8, decimal_places=3, null=True, blank=True)
    released_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "réservation"
        constraints = [
            # Au plus une réservation ACTIVE ou COMPLETED par lot (P3, §3.4).
            models.UniqueConstraint(
                fields=["lot"],
                condition=Q(status__in=["ACTIVE", "COMPLETED"]),
                name="reservation_one_active_or_completed_per_lot",
            ),
        ]

    def __str__(self):
        return f"Réservation {self.pk} du lot {self.lot_id}"

    @property
    def attested_value_cents(self) -> int | None:
        """F-10 : valeur à reprendre dans l'attestation, None tant que le commerce doit la confirmer."""
        if self.lot.confirmed_value_cents is not None:
            return self.lot.confirmed_value_cents
        if self.collected_weight_kg == self.lot.weight_kg:
            return self.lot.declared_value_cents
        return None

    @property
    def needs_value_confirmation(self) -> bool:
        return self.status == ReservationStatus.COMPLETED and self.attested_value_cents is None

    @property
    def prorata_value_cents(self) -> int:
        """RG-09 : valeur déclarée ajustée au poids collecté, proposée au commerce."""
        value = self.lot.declared_value_cents * self.collected_weight_kg / self.lot.weight_kg
        return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


class LotEvent(models.Model):
    """Trace horodatée de chaque changement de statut d'un lot."""

    lot = models.ForeignKey(Lot, on_delete=models.PROTECT, related_name="events")
    from_status = models.CharField(max_length=15, choices=LotStatus.choices, blank=True)
    to_status = models.CharField(max_length=15, choices=LotStatus.choices)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "événement de lot"
        ordering = ["created_at", "pk"]

    def __str__(self):
        return f"{self.lot_id}: {self.from_status or '∅'} → {self.to_status}"
