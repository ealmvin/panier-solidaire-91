"""Règles métier des lots.

Toutes les transitions de statut passent par `transition` (P3, §3.3) : une transition
absente de la table lève `InvalidTransition`, et chaque transition crée un `LotEvent`.
"""

from django.db import transaction

from .models import Lot, LotEvent, LotStatus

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
