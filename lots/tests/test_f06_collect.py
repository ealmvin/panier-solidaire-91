"""F-06 / US-07 : la collecte est confirmée sur place en deux actions, avec le poids réel."""

from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone

from lots.models import LotEvent, LotStatus, Reservation, ReservationStatus
from lots.services import ReservationError, collect_reservation, reserve_lot


@pytest.fixture
def reservation(merchant, make_lot, charity_user):
    return reserve_lot(make_lot(merchant, weight_kg=Decimal("20.000")), charity_user)


@pytest.mark.django_db
def test_f06_collect_in_two_actions(client, reservation, charity_user):
    client.force_login(charity_user)
    url = reverse("lots:collect", args=[reservation.pk])

    # Action 1 : ouvrir la confirmation depuis « Mes réservations » ; le poids est déjà rempli.
    assert url in client.get(reverse("lots:charity_reservations")).content.decode()
    assert 'value="20"' in client.get(url).content.decode()
    # Action 2 : valider, ici après correction du poids avec une virgule.
    before = timezone.now()
    response = client.post(url, {"collected_weight_kg": "18,5"}, follow=True)

    assert "18,5 kg" in response.content.decode()
    reservation.refresh_from_db()
    assert reservation.status == ReservationStatus.COMPLETED
    assert reservation.collected_weight_kg == Decimal("18.5")
    assert before <= reservation.collected_at <= timezone.now()
    assert reservation.lot.status == LotStatus.COLLECTED
    event = LotEvent.objects.filter(lot=reservation.lot).last()
    assert (event.from_status, event.to_status, event.actor) == ("RESERVED", "COLLECTED", charity_user)


@pytest.mark.django_db
@pytest.mark.parametrize("weight", ["0", "-2", "", "beaucoup", "1000000"])
def test_f06_invalid_weight_is_refused(client, reservation, charity_user, weight):
    client.force_login(charity_user)
    response = client.post(reverse("lots:collect", args=[reservation.pk]), {"collected_weight_kg": weight})
    assert response.status_code == 200
    assert response.context["form"].errors
    reservation.refresh_from_db()
    assert reservation.status == ReservationStatus.ACTIVE


@pytest.mark.django_db
def test_f06_only_the_holder_can_collect(client, reservation, cold_charity_user):
    client.force_login(cold_charity_user)
    url = reverse("lots:collect", args=[reservation.pk])
    assert client.post(url, {"collected_weight_kg": "5"}).status_code == 404
    with pytest.raises(ReservationError, match="Seule l'association"):
        collect_reservation(reservation, cold_charity_user, Decimal("5"))
    reservation.lot.refresh_from_db()
    assert reservation.lot.status == LotStatus.RESERVED


@pytest.mark.django_db
def test_f06_second_confirmation_does_not_change_weight(client, reservation, charity_user):
    collect_reservation(reservation, charity_user, Decimal("18"))
    client.force_login(charity_user)
    client.post(reverse("lots:collect", args=[reservation.pk]), {"collected_weight_kg": "99"})
    with pytest.raises(ReservationError, match="déjà confirmée"):
        collect_reservation(reservation, charity_user, Decimal("99"))
    assert Reservation.objects.get().collected_weight_kg == Decimal("18")


@pytest.mark.django_db
def test_f06_service_guards(reservation, charity_user):
    with pytest.raises(ReservationError, match="supérieur à zéro"):
        collect_reservation(reservation, charity_user, Decimal("0"))
    Reservation.objects.update(status=ReservationStatus.RELEASED)
    with pytest.raises(ReservationError, match="plus en cours"):
        collect_reservation(reservation, charity_user, Decimal("5"))


@pytest.mark.django_db
def test_f06_merchant_sees_collection(client, merchant, reservation, charity_user):
    """F-02 : la gérante sait que son pain a été récupéré, par qui et combien."""
    collect_reservation(reservation, charity_user, Decimal("18.5"))
    client.force_login(merchant)
    listing = client.get(reverse("lots:merchant_lot_list")).content.decode()
    detail = client.get(reverse("lots:merchant_lot_detail", args=[reservation.lot_id])).content.decode()
    assert "Collecté par Accueil Fraternel de Corbeil" in listing
    assert "<dt>Poids réel</dt><dd>18,5 kg</dd>" in detail
