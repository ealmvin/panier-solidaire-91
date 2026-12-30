"""F-10 : émission et annulation des attestations de don.

Une attestation émise n'est jamais modifiée (RG-10) : une erreur se corrige par une annulation,
puis par une nouvelle attestation qui cite celle qu'elle remplace.
"""

import hashlib
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from accounts.models import Role
from lots.models import Lot, Reservation
from lots.services import collected_reservations

from .models import CertificateLot, CertificateSequence, CertificateStatus, DonationCertificate
from .pdf import PdfUnavailable, render_certificate


class CertificateError(Exception):
    """Émission ou annulation impossible ; le message est affiché tel quel à la coordination."""


@dataclass
class Draft:
    """Contenu d'une attestation avant son émission, et ce qui empêche encore de l'émettre."""

    ready: list[Reservation] = field(default_factory=list)
    to_confirm: list[Reservation] = field(default_factory=list)
    missing_mentions: list[str] = field(default_factory=list)

    @property
    def total_value_cents(self) -> int:
        return sum(r.attested_value_cents for r in self.ready)

    @property
    def total_value_euros(self):
        return self.total_value_cents / 100

    @property
    def total_weight_kg(self) -> Decimal:
        return sum((r.collected_weight_kg for r in self.ready), Decimal(0))

    @property
    def can_be_issued(self) -> bool:
        return bool(self.ready) and not self.to_confirm and not self.missing_mentions


def prepare_draft(merchant, period_start: date, period_end: date) -> Draft:
    """Lots collectés sur la période, hors lots déjà repris dans une attestation émise."""
    attested = CertificateLot.objects.filter(certificate__status=CertificateStatus.ISSUED).values("lot")
    draft = Draft()
    for reservation in collected_reservations(merchant, period_start, period_end).exclude(lot__in=attested):
        (draft.to_confirm if reservation.needs_value_confirmation else draft.ready).append(reservation)
    if not merchant.siren:
        draft.missing_mentions.append("SIRET")
    if not merchant.legal_form:
        draft.missing_mentions.append("forme juridique")
    return draft


def _next_number(year: int) -> str:
    """Numéro suivant de l'année, sans trou : un échec de l'émission annule aussi l'incrément."""
    sequence = CertificateSequence.objects.get(year=year)
    sequence.last_value += 1
    sequence.save(update_fields=["last_value"])
    return f"{settings.CERTIFICATE_PREFIX}-{year}-{sequence.last_value:05d}"


def _check_coordinator(user) -> None:
    if user.role != Role.COORDINATOR:
        raise CertificateError("Seule la coordination gère les attestations de don.")


@transaction.atomic
def issue_certificate(merchant, period_start: date, period_end: date, user) -> DonationCertificate:
    """Émet l'attestation numérotée des lots collectés d'un commerce sur une période."""
    _check_coordinator(user)
    missing = [label for key, label in ASSOCIATION_MENTIONS.items() if not settings.ASSOCIATION[key]]
    if missing:
        raise CertificateError(f"Paramètres de l'association à compléter : {', '.join(missing)}.")
    now = timezone.now()
    year = timezone.localdate(now).year
    # Ce verrou met les émissions en file : deux attestations ne peuvent reprendre le même lot
    # ni recevoir le même numéro. Il est donc pris avant de lire les lots.
    CertificateSequence.objects.get_or_create(year=year)
    CertificateSequence.objects.select_for_update().get(year=year)
    # Les lots sont verrouillés avant d'être lus : le commerce ne peut plus changer une valeur en cours de route.
    list(Lot.objects.select_for_update().filter(merchant=merchant, status="COLLECTED").values_list("pk"))

    draft = prepare_draft(merchant, period_start, period_end)
    if draft.missing_mentions:
        raise CertificateError(f"Fiche du commerce à compléter : {', '.join(draft.missing_mentions)}.")
    if draft.to_confirm:
        raise CertificateError("Le commerce doit d'abord confirmer la valeur des lots dont le poids a changé.")
    if not draft.ready:
        raise CertificateError("Aucun lot collecté à attester sur cette période.")

    certificate = DonationCertificate.objects.create(
        number=_next_number(year),
        merchant=merchant,
        period_start=period_start,
        period_end=period_end,
        issued_at=now,
        issued_by=user,
        total_value_cents=draft.total_value_cents,
        total_weight_kg=draft.total_weight_kg,
    )
    lines = CertificateLot.objects.bulk_create(
        CertificateLot(
            certificate=certificate,
            lot=r.lot,
            category=r.lot.category,
            description=r.lot.description,
            quantity=r.lot.quantity,
            unit=r.lot.unit,
            collected_at=r.collected_at,
            weight_kg=r.collected_weight_kg,
            value_cents=r.attested_value_cents,
        )
        for r in draft.ready
    )
    replaced = DonationCertificate.objects.filter(
        status=CertificateStatus.CANCELLED,
        replaced_by__isnull=True,
        pk__in=CertificateLot.objects.filter(lot__in=[r.lot_id for r in draft.ready]).values("certificate"),
    )
    replaced_numbers = sorted(replaced.values_list("number", flat=True))
    replaced.update(replaced_by=certificate)
    try:
        certificate.pdf = render_certificate(certificate, lines, replaced_numbers)
    except PdfUnavailable as error:
        raise CertificateError(str(error)) from error
    certificate.pdf_sha256 = hashlib.sha256(certificate.pdf).hexdigest()
    certificate.save(update_fields=["pdf", "pdf_sha256"])
    return certificate


ASSOCIATION_MENTIONS = {
    "name": "nom",
    "registration_number": "RNA ou SIREN",
    "address": "adresse",
    "city": "commune",
    "purpose": "objet",
    "signatory": "signataire",
}


@transaction.atomic
def cancel_certificate(certificate: DonationCertificate, user, reason: str) -> DonationCertificate:
    """Annule une attestation : ses lots redeviennent attestables, le PDF et le numéro sont conservés."""
    _check_coordinator(user)
    if not reason.strip():
        raise CertificateError("Indiquez le motif de l'annulation.")
    locked = DonationCertificate.objects.select_for_update().defer("pdf").get(pk=certificate.pk)
    if locked.status != CertificateStatus.ISSUED:
        raise CertificateError("Cette attestation est déjà annulée.")
    locked.status = CertificateStatus.CANCELLED
    locked.cancelled_at = timezone.now()
    locked.cancelled_by = user
    locked.cancellation_reason = reason.strip()
    locked.save(update_fields=["status", "cancelled_at", "cancelled_by", "cancellation_reason"])
    return locked
