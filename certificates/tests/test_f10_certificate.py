"""F-10 / US-09 : attestation de don numérotée d'un commerce sur une période."""

import hashlib
import sys
import threading
from datetime import date, datetime, timedelta
from decimal import Decimal
from io import BytesIO

import pytest
from django.db import connection, connections
from django.urls import reverse
from django.utils import timezone
from pypdf import PdfReader

from certificates.models import CertificateSequence, CertificateStatus, DonationCertificate
from certificates.services import CertificateError, cancel_certificate, issue_certificate, prepare_draft
from lots.models import Reservation
from lots.services import ValueConfirmationError, collect_reservation, confirm_lot_value, reserve_lot

START, END = date(2026, 9, 1), date(2026, 9, 30)
YEAR = timezone.localdate().year


def paris(*args):
    return timezone.make_aware(datetime(*args))


def pdf_text(certificate):
    text = "\n".join(page.extract_text() for page in PdfReader(BytesIO(bytes(certificate.pdf))).pages)
    return " ".join(text.replace("\xa0", " ").replace("’", "'").split())


@pytest.fixture
def donor(merchant):
    org = merchant.organization
    org.legal_form, org.registration_number = "SARL", "12345678900012"
    org.save()
    return org


@pytest.fixture
def collect(donor, merchant, make_lot, charity_user):
    """Lot collecté à une date donnée ; par défaut, le poids réel est celui de la déclaration."""

    def _collect(when=None, weight=None, **kw):
        lot = make_lot(merchant, **kw)
        reservation = collect_reservation(reserve_lot(lot, charity_user), charity_user, weight or lot.weight_kg)
        Reservation.objects.filter(pk=reservation.pk).update(collected_at=when or paris(2026, 9, 15, 10))
        return reservation.lot

    return _collect


@pytest.mark.django_db
def test_f10_model_example_is_issued_in_one_click(client, coordinator, donor, collect):
    """L'exemple du modèle validé le 30/12/2026 : 3 lots, 422 kg, 1 522,00 €."""
    for day, category, description, quantity, unit, weight, cents in [
        (6, "MIXED", "palette mixte", 1, "PALLET", "310", 124000),
        (15, "DAIRY", "yaourts nature", 12, "CRATE", "48", 13200),
        (22, "FRUITS_VEGETABLES", "légumes variés", 8, "CRATE", "64", 15000),
    ]:
        collect(
            paris(2026, 9, day, 11),
            category=category,
            description=description,
            quantity=quantity,
            unit=unit,
            weight_kg=Decimal(weight),
            declared_value_cents=cents,
        )
    client.force_login(coordinator)
    data = {"merchant": donor.pk, "period_start": START, "period_end": END}
    preview = client.get(reverse("certificates:issue"), data).content.decode().replace("\xa0", " ")
    assert "422 kg" in preview
    assert "1 522,00 €" in preview

    response = client.post(reverse("certificates:issue"), data)

    certificate = DonationCertificate.objects.get()
    assert response.url == reverse("certificates:detail", args=[certificate.pk])
    assert certificate.number == f"PS91-{YEAR}-00001"
    text = pdf_text(certificate)
    for mention in [
        "article 238 bis du code général des impôts",
        f"N° PS91-{YEAR}-00001",
        "du 1er septembre 2026 au 30 septembre 2026",
        "Association loi 1901",
        "RNA ou SIREN : W913000000",
        "Objet : collecte de denrées alimentaires",
        "Forme juridique : SARL",
        "SIREN : 123456789",
        "Mixte (palette) : palette mixte 1 palette 310 1 240,00",
        "yaourts nature 12 cagettes 48 132,00",
        "Total : 3 lots 422 1 522,00",
        "1 522,00 €, soit mille cinq cent vingt-deux euros.",
        "sous sa seule responsabilité",
        "données sans contrepartie",
        "Bernard Huet, président",
    ]:
        assert mention in text, mention


@pytest.mark.django_db
def test_f10_download_serves_the_archived_pdf(client, coordinator, donor, collect):
    collect()
    certificate = issue_certificate(donor, START, END, coordinator)
    client.force_login(coordinator)
    response = client.get(reverse("certificates:download", args=[certificate.pk]))
    assert response["Content-Type"] == "application/pdf"
    assert f"attestation-{certificate.number}.pdf" in response["Content-Disposition"]
    assert response.content.startswith(b"%PDF")
    assert hashlib.sha256(response.content).hexdigest() == certificate.pdf_sha256


@pytest.mark.django_db
def test_f10_pdf_is_tagged_for_screen_readers(coordinator, donor, collect):
    collect()
    root = PdfReader(BytesIO(issue_certificate(donor, START, END, coordinator).pdf)).trailer["/Root"]
    assert root["/Lang"] == "fr"
    assert root["/MarkInfo"]["/Marked"]


@pytest.mark.django_db
def test_f10_only_collected_lots_of_the_period(
    coordinator, donor, collect, merchant, make_lot, charity_user, make_user, make_org
):
    inside = [collect(paris(2026, 9, 1, 0, 5)), collect(paris(2026, 9, 30, 23, 55))]  # bornes, heure de Paris
    collect(paris(2026, 8, 31, 23, 55))
    collect(paris(2026, 10, 1, 0, 5))
    make_lot(merchant)
    reserve_lot(make_lot(merchant), charity_user)
    make_lot(make_user("MERCHANT", make_org(name="Primeur Bio d'Essonne")), status="COLLECTED")

    certificate = issue_certificate(donor, START, END, coordinator)

    assert [line.lot for line in certificate.lines.all()] == inside
    assert certificate.total_value_cents == 9000


@pytest.mark.django_db
def test_f10_lot_is_never_attested_twice(coordinator, donor, collect):
    collect()
    issue_certificate(donor, START, END, coordinator)
    with pytest.raises(CertificateError, match="Aucun lot"):
        issue_certificate(donor, START, END, coordinator)
    late = collect()
    second = issue_certificate(donor, START, END, coordinator)
    assert [line.lot for line in second.lines.all()] == [late]
    assert second.number.endswith("-00002")


@pytest.mark.django_db
def test_f10_value_must_be_confirmed_when_weight_differs(client, coordinator, donor, collect, merchant):
    lot = collect(weight=Decimal("4"))
    client.force_login(coordinator)
    data = {"merchant": donor.pk, "period_start": START, "period_end": END}
    content = client.post(reverse("certificates:issue"), data).content.decode()
    assert "Valeurs à confirmer par le commerce" in content
    assert "Émettre l'attestation" not in content
    assert not DonationCertificate.objects.exists()

    confirm_lot_value(lot, merchant, 2850)
    certificate = issue_certificate(donor, START, END, coordinator)
    line = certificate.lines.get()
    assert (line.weight_kg, line.value_cents) == (Decimal("4"), 2850)
    with pytest.raises(ValueConfirmationError, match="déjà dans une attestation"):
        confirm_lot_value(lot, merchant, 9900)


@pytest.mark.django_db
def test_f10_missing_donor_mentions_block_the_issue(client, coordinator, donor, collect):
    collect()
    donor.legal_form = donor.registration_number = ""
    donor.save()
    client.force_login(coordinator)
    data = {"merchant": donor.pk, "period_start": START, "period_end": END}
    content = client.post(reverse("certificates:issue"), data).content.decode()
    assert "SIRET, forme juridique" in content
    assert reverse("organizations:donor_identity", args=[donor.pk]) in content
    assert not DonationCertificate.objects.exists()


@pytest.mark.django_db
def test_f10_missing_association_number_blocks_the_issue(settings, coordinator, donor, collect):
    collect()
    settings.ASSOCIATION = {**settings.ASSOCIATION, "registration_number": ""}
    with pytest.raises(CertificateError, match="RNA ou SIREN"):
        issue_certificate(donor, START, END, coordinator)


@pytest.mark.django_db
def test_f10_cancel_then_replace(client, coordinator, donor, collect):
    lot = collect()
    first = issue_certificate(donor, START, END, coordinator)
    client.force_login(coordinator)
    cancel_url = reverse("certificates:cancel", args=[first.pk])
    assert client.post(cancel_url, {"reason": " "}).context["form"].errors
    content = client.post(cancel_url, {"reason": "Adresse erronée"}, follow=True).content.decode()
    assert "Adresse erronée" in content
    assert "Préparer la nouvelle attestation" in content

    second = issue_certificate(donor, START, END, coordinator)

    old = DonationCertificate.objects.get(pk=first.pk)
    assert (old.status, old.replaced_by, old.cancelled_by) == (CertificateStatus.CANCELLED, second, coordinator)
    assert bytes(old.pdf) == first.pdf  # le PDF annulé reste consultable à l'identique
    assert f"Annule et remplace l'attestation n° {first.number}." in pdf_text(second)
    assert second.lines.get().lot == lot
    assert first.number in client.get(reverse("certificates:detail", args=[second.pk])).content.decode()
    listing = client.get(reverse("certificates:list")).content.decode()
    assert first.number in listing and second.number in listing
    with pytest.raises(CertificateError, match="déjà annulée"):
        cancel_certificate(first, coordinator, "encore")


@pytest.mark.django_db
def test_f10_snapshot_survives_later_changes(coordinator, donor, collect):
    lot = collect()
    certificate = issue_certificate(donor, START, END, coordinator)
    lot.description, lot.declared_value_cents = "Autre chose", 1
    lot.save()
    line = certificate.lines.get()
    assert (line.description, line.value_cents, line.quantity_label) == ("Pain de la veille", 4500, "20 pièces")


@pytest.mark.django_db
def test_f10_failed_pdf_leaves_no_certificate_nor_gap(monkeypatch, coordinator, donor, collect):
    """Sans Pango, l'import de WeasyPrint échoue : message clair, et aucun numéro consommé."""
    collect()

    class Broken:
        def find_spec(self, name, path=None, target=None):
            if name == "weasyprint":
                raise OSError("cannot load library 'libpango'")

    with monkeypatch.context() as patch:
        patch.delitem(sys.modules, "weasyprint", raising=False)
        patch.setattr(sys, "meta_path", [Broken(), *sys.meta_path])
        with pytest.raises(CertificateError, match="Pango"):
            issue_certificate(donor, START, END, coordinator)
    assert not DonationCertificate.objects.exists()
    assert not CertificateSequence.objects.exists()
    assert issue_certificate(donor, START, END, coordinator).number.endswith("-00001")


@pytest.mark.django_db
def test_f10_text_of_a_lot_is_escaped(coordinator, donor, collect):
    collect(description='<img src="file:///etc/passwd"> & pain')
    assert '<img src="file:///etc/passwd"> & pain' in pdf_text(issue_certificate(donor, START, END, coordinator))


@pytest.mark.django_db
def test_f10_merchant_cannot_issue_nor_cancel(merchant, coordinator, donor, collect):
    collect()
    with pytest.raises(CertificateError, match="Seule la coordination"):
        issue_certificate(donor, START, END, merchant)
    certificate = issue_certificate(donor, START, END, coordinator)
    with pytest.raises(CertificateError, match="Seule la coordination"):
        cancel_certificate(certificate, merchant, "motif")


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("start", "end", "message"),
    [
        ("2026-09-30", "2026-09-01", "après son début"),
        ("2025-01-01", "2026-01-01", "12 mois"),
        ("2026-09-01", str(timezone.localdate() + timedelta(days=1)), "après aujourd"),
    ],
)
def test_f10_invalid_period_is_refused(client, coordinator, donor, start, end, message):
    client.force_login(coordinator)
    data = {"merchant": donor.pk, "period_start": start, "period_end": end}
    response = client.get(reverse("certificates:issue"), data)
    assert message in str(response.context["form"].errors)
    assert response.context["draft"] is None


@pytest.mark.django_db
def test_f10_full_year_is_accepted(client, coordinator, donor):
    client.force_login(coordinator)
    data = {"merchant": donor.pk, "period_start": "2025-01-01", "period_end": "2025-12-31"}
    content = client.get(reverse("certificates:issue"), data).content.decode()
    assert "Aucun lot collecté à attester" in content


@pytest.mark.django_db(transaction=True)
@pytest.mark.skipif(connection.vendor != "postgresql", reason="verrous de ligne propres à PostgreSQL")
def test_f10_simultaneous_issues_attest_the_lot_once(coordinator, donor, collect):
    collect()
    barrier, results = threading.Barrier(2), []

    def attempt():
        try:
            barrier.wait()
            results.append(issue_certificate(donor, START, END, coordinator).number)
        except CertificateError as error:
            results.append(str(error))
        finally:
            connections.close_all()

    threads = [threading.Thread(target=attempt) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(results) == ["Aucun lot collecté à attester sur cette période.", f"PS91-{YEAR}-00001"]
    assert not prepare_draft(donor, START, END).ready
