"""Règles métier des lots.

Toutes les transitions de statut passent par `transition` (P3, §3.3) : une transition
absente de la table lève `InvalidTransition`, et chaque transition crée un `LotEvent`.
"""

from datetime import date, datetime, timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Prefetch
from django.utils import timezone

from organizations.models import ColdTransport, OrganizationType

from .models import (
    ExpiryType,
    Lot,
    LotEvent,
    LotStatus,
    Reservation,
    ReservationStatus,
    StorageType,
)

S = LotStatus

# Table des transitions autorisées de la partie 3, §3.3.
ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    S.AVAILABLE: frozenset({S.RESERVED, S.CANCELLED, S.EXPIRED}),
    S.RESERVED: frozenset({S.AVAILABLE, S.COLLECTED, S.CANCELLED, S.NOT_COLLECTED}),
    S.COLLECTED: frozenset(),
    S.NOT_COLLECTED: frozenset(),
    S.EXPIRED: frozenset(),
    S.CANCELLED: frozenset(),
}


class InvalidTransition(Exception):
    def __init__(self, lot: Lot, to_status: str):
        self.lot = lot
        self.to_status = to_status
        super().__init__(f"Transition interdite pour le lot {lot.pk} : {lot.status} → {to_status}")


def record_creation(lot: Lot, actor) -> LotEvent:
    """Trace la naissance d'un lot (→ AVAILABLE)."""
    return LotEvent.objects.create(lot=lot, from_status="", to_status=lot.status, actor=actor)


@transaction.atomic
def transition(lot: Lot, to_status: str, actor) -> Lot:
    """Fait passer un lot dans un nouveau statut, en vérifiant la table et en traçant l'événement.

    Le lot est relu sous verrou (SELECT … FOR UPDATE) pour que deux transitions
    concurrentes ne partent pas du même statut.
    """
    locked = Lot.objects.select_for_update().get(pk=lot.pk)
    if to_status not in ALLOWED_TRANSITIONS.get(locked.status, frozenset()):
        raise InvalidTransition(locked, to_status)
    from_status = locked.status
    locked.status = to_status
    locked.save(update_fields=["status", "updated_at"])
    LotEvent.objects.create(lot=locked, from_status=from_status, to_status=to_status, actor=actor)
    lot.status = to_status
    return locked


class LotValidationError(Exception):
    """Règle métier non respectée lors de la déclaration ; `field` désigne le champ fautif."""

    def __init__(self, message: str, field: str | None = None):
        self.field = field
        super().__init__(message)


def validate_lot_rules(
    *, expiry_type: str, expiry_date: date, pickup_start: datetime, pickup_end: datetime, now: datetime | None = None
) -> None:
    """Règles de F-01 et de la garde « → AVAILABLE » (P3, §3.3)."""
    now = now or timezone.now()
    if pickup_end <= pickup_start:
        raise LotValidationError("La fin du créneau doit être après son début.", "pickup_end")
    if pickup_end <= now:
        raise LotValidationError("Le créneau de retrait est déjà terminé.", "pickup_end")
    if expiry_type == ExpiryType.USE_BY and timezone.localdate(pickup_end) > expiry_date:
        raise LotValidationError(
            "Le créneau finit après la DLC : une denrée ne peut pas être donnée après sa date limite de consommation.",
            "pickup_end",
        )


@transaction.atomic
def declare_lot(user, **data) -> Lot:
    """F-01 : crée un lot AVAILABLE pour la structure APPROVED de l'utilisateur, et trace sa naissance."""
    organization = user.organization
    if organization is None or not organization.is_approved:
        raise LotValidationError("Votre structure doit être validée par la coordination pour déclarer un lot.")
    validate_lot_rules(
        expiry_type=data["expiry_type"],
        expiry_date=data["expiry_date"],
        pickup_start=data["pickup_start"],
        pickup_end=data["pickup_end"],
    )
    lot = Lot.objects.create(merchant=organization, created_by=user, status=LotStatus.AVAILABLE, **data)
    record_creation(lot, user)
    return lot


def last_lot_initial(organization, today: date | None = None) -> dict:
    """Valeurs préremplies depuis le dernier lot du commerce (F-01), dates recalées sur aujourd'hui."""
    last = Lot.objects.filter(merchant=organization).order_by("-created_at").first()
    if last is None:
        return {}
    today = today or timezone.localdate()
    shelf_days = max((last.expiry_date - timezone.localdate(last.created_at)).days, 0)
    start_local = timezone.localtime(last.pickup_start)
    duration = last.pickup_end - last.pickup_start
    pickup_start = timezone.make_aware(datetime.combine(today, start_local.time().replace(second=0, microsecond=0)))
    if pickup_start + duration <= timezone.now():
        pickup_start += timedelta(days=1)
    return {
        "category": last.category,
        "description": last.description,
        "quantity": last.quantity,
        "unit": last.unit,
        "weight_kg": last.weight_kg,
        "declared_value": Decimal(last.declared_value_cents) / 100,
        "storage_type": last.storage_type,
        "expiry_type": last.expiry_type,
        "expiry_date": today + timedelta(days=shelf_days),
        "pickup_start": timezone.localtime(pickup_start),
        "pickup_end": timezone.localtime(pickup_start + duration),
    }


# H-4 : conservations qu'une association peut transporter selon son équipement (à valider par la référente).
TRANSPORTABLE_STORAGE: dict[str, tuple[str, ...]] = {
    ColdTransport.NONE: (StorageType.AMBIENT,),
    ColdTransport.ISOTHERMAL: (StorageType.AMBIENT, StorageType.CHILLED),
    ColdTransport.VEHICLE: (StorageType.AMBIENT, StorageType.CHILLED, StorageType.FROZEN),
}


def available_lots_for(charity, now: datetime | None = None):
    """F-04 : lots réservables par une association, le créneau qui finit le plus tôt d'abord.

    Un lot froid n'est proposé qu'aux associations équipées pour le transporter (H-4). Un lot dont le créneau est
    terminé est masqué ici, car la tâche qui le passera EXPIRED (T-02) n'existe pas encore.
    """
    lots = Lot.objects.filter(
        status=LotStatus.AVAILABLE,
        pickup_end__gt=now or timezone.now(),
        storage_type__in=TRANSPORTABLE_STORAGE[charity.cold_transport],
    )
    return lots.select_related("merchant").order_by("pickup_end", "pk")


class ReservationError(Exception):
    """Réservation ou collecte impossible ; le message est affiché tel quel à l'association."""


class LotAlreadyReserved(ReservationError):
    """Une autre association a été plus rapide."""


@transaction.atomic
def reserve_lot(lot: Lot, user) -> Reservation:
    """F-05 : réserve un lot pour l'association de l'utilisateur, première arrivée servie.

    Le verrou est pris avant toute vérification : de deux demandes simultanées, la seconde attend
    la fin de la première puis lit le statut RESERVED. L'index unique partiel sur Reservation reste
    le dernier rempart. Refaire sa propre réservation (double appui) renvoie celle qui existe.
    """
    charity = user.organization
    if charity is None or charity.type != OrganizationType.CHARITY or not charity.is_approved:
        raise ReservationError("Votre association doit être validée par la coordination pour réserver un lot.")
    locked = Lot.objects.select_for_update().get(pk=lot.pk)
    if locked.status == LotStatus.RESERVED:
        own = locked.reservations.filter(status=ReservationStatus.ACTIVE, charity=charity).first()
        if own is not None:
            return own
        raise LotAlreadyReserved("Lot déjà réservé par une autre association.")
    if locked.status != LotStatus.AVAILABLE or locked.pickup_end <= timezone.now():
        raise ReservationError("Ce lot n'est plus disponible.")
    if locked.storage_type not in TRANSPORTABLE_STORAGE[charity.cold_transport]:
        if locked.storage_type == StorageType.FROZEN:
            raise ReservationError("Ce lot est surgelé : il faut un véhicule frigorifique pour le réserver.")
        raise ReservationError(
            "Ce lot est réfrigéré : il faut un sac isotherme avec plaques de froid ou un véhicule frigorifique "
            "pour le réserver."
        )
    transition(locked, LotStatus.RESERVED, user)
    return Reservation.objects.create(lot=locked, charity=charity, reserved_by=user)


@transaction.atomic
def collect_reservation(reservation: Reservation, user, weight_kg: Decimal) -> Reservation:
    """F-06 : l'association titulaire confirme l'enlèvement et le poids réel ; le lot passe COLLECTED."""
    lot = Lot.objects.select_for_update().get(pk=reservation.lot_id)
    current = Reservation.objects.get(pk=reservation.pk)  # relue sous le verrou du lot
    if user.organization is None or current.charity_id != user.organization_id:
        raise ReservationError("Seule l'association qui a réservé ce lot peut confirmer sa collecte.")
    if current.status == ReservationStatus.COMPLETED:
        raise ReservationError("La collecte de ce lot est déjà confirmée.")
    if current.status != ReservationStatus.ACTIVE:
        raise ReservationError("Cette réservation n'est plus en cours.")
    if weight_kg <= 0:
        raise ReservationError("Le poids réel doit être supérieur à zéro.")
    transition(lot, LotStatus.COLLECTED, user)
    current.status = ReservationStatus.COMPLETED
    current.collected_at = timezone.now()
    current.collected_weight_kg = weight_kg
    current.save(update_fields=["status", "collected_at", "collected_weight_kg"])
    return current


class ValueConfirmationError(Exception):
    """Valeur non modifiable ; le message est affiché tel quel au commerce."""


@transaction.atomic
def confirm_lot_value(lot: Lot, user, value_cents: int) -> Lot:
    """F-10 : le commerce, seul responsable de la valeur, la confirme après un écart de poids (RG-09).

    Il peut corriger sa réponse tant que le lot ne figure pas dans une attestation émise.
    """
    locked = Lot.objects.select_for_update().get(pk=lot.pk)
    if user.organization_id is None or locked.merchant_id != user.organization_id:
        raise ValueConfirmationError("Seul le commerce qui a donné ce lot peut confirmer sa valeur.")
    reservation = locked.reservations.filter(status=ReservationStatus.COMPLETED).first()
    if reservation is None or reservation.collected_weight_kg == locked.weight_kg:
        raise ValueConfirmationError("La valeur de ce lot n'est pas à confirmer.")
    if locked.certificate_lines.filter(certificate__status="ISSUED").exists():
        raise ValueConfirmationError("Ce lot figure déjà dans une attestation : contactez la coordination.")
    locked.confirmed_value_cents = value_cents
    locked.value_confirmed_at = timezone.now()
    locked.value_confirmed_by = user
    locked.save(update_fields=["confirmed_value_cents", "value_confirmed_at", "value_confirmed_by", "updated_at"])
    return locked


def collected_reservations(merchant, date_from: date, date_to: date):
    """F-10 : collectes confirmées d'un commerce sur une période, bornes comprises."""
    return (
        Reservation.objects.filter(
            status=ReservationStatus.COMPLETED,
            lot__status=LotStatus.COLLECTED,
            lot__merchant=merchant,
            collected_at__date__range=(date_from, date_to),
        )
        .select_related("lot")
        .order_by("collected_at", "pk")
    )


CURRENT_RESERVATION_STATUSES = (ReservationStatus.ACTIVE, ReservationStatus.COMPLETED)


def with_current_reservation(lots):
    """Attache à chaque lot sa réservation en cours ou honorée (`current_reservations`, 0 ou 1 élément)."""
    current = Reservation.objects.filter(status__in=CURRENT_RESERVATION_STATUSES).select_related("charity", "lot")
    return lots.prefetch_related(Prefetch("reservations", queryset=current, to_attr="current_reservations"))


def network_lots(*, status="", merchant=None, charity=None, date_from=None, date_to=None):
    """F-09 : tous les lots du réseau, filtrés ; la période porte sur le jour de début du retrait."""
    lots = Lot.objects.select_related("merchant").order_by("-pickup_start", "-pk")
    if status:
        lots = lots.filter(status=status)
    if merchant:
        lots = lots.filter(merchant=merchant)
    if charity:
        # Au plus une réservation de ces statuts par lot (contrainte d'unicité) : pas de doublon.
        lots = lots.filter(reservations__charity=charity, reservations__status__in=CURRENT_RESERVATION_STATUSES)
    if date_from:
        lots = lots.filter(pickup_start__date__gte=date_from)
    if date_to:
        lots = lots.filter(pickup_start__date__lte=date_to)
    return with_current_reservation(lots)
