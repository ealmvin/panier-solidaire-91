"""F-05 / US-06 : une association réserve un lot en un geste, et elle est seule à l'avoir."""

import threading
from datetime import timedelta

import pytest
from django.db import IntegrityError, connection, transaction
from django.urls import reverse
from django.utils import timezone

from lots.models import LotEvent, LotStatus, Reservation, ReservationStatus
from lots.services import LotAlreadyReserved, ReservationError, reserve_lot


@pytest.mark.django_db
def test_f05_reserve_lot_in_one_action(client, merchant, make_lot, charity_user):
    lot = make_lot(merchant)
    client.force_login(charity_user)

    response = client.post(reverse("lots:reserve", args=[lot.pk]), follow=True)
    assert response.redirect_chain == [(reverse("lots:charity_reservations"), 302)]
    assert "réservé" in response.content.decode()
    assert merchant.organization.phone in response.content.decode()
    lot.refresh_from_db()
    assert lot.status == LotStatus.RESERVED
    reservation = Reservation.objects.get(lot=lot)
    assert (reservation.charity, reservation.reserved_by, reservation.status) == (
        charity_user.organization,
        charity_user,
        ReservationStatus.ACTIVE,
    )
    event = LotEvent.objects.get(lot=lot)
    assert (event.from_status, event.to_status, event.actor) == ("AVAILABLE", "RESERVED", charity_user)


@pytest.mark.django_db(transaction=True)
@pytest.mark.skipif(not connection.features.has_select_for_update, reason="verrou de ligne : test réservé à PostgreSQL")
def test_f05_reserve_lot_twice(merchant, make_lot, charity_user, cold_charity_user):
    """Deux réservations vraiment simultanées (deux connexions) : une seule réussit."""
    lot = make_lot(merchant)
    barrier = threading.Barrier(2, timeout=10)
    results = []

    def attempt(user):
        try:
            barrier.wait()
            results.append(reserve_lot(lot, user))
        except Exception as error:
            results.append(error)
        finally:
            connection.close()

    threads = [threading.Thread(target=attempt, args=(user,)) for user in (charity_user, cold_charity_user)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=15)

    assert sorted(type(result).__name__ for result in results) == ["LotAlreadyReserved", "Reservation"]
    assert Reservation.objects.filter(lot=lot, status=ReservationStatus.ACTIVE).count() == 1
    assert LotEvent.objects.filter(lot=lot, to_status=LotStatus.RESERVED).count() == 1


@pytest.mark.django_db
def test_f05_second_charity_is_told_already_reserved(client, merchant, make_lot, charity_user, cold_charity_user):
    lot = make_lot(merchant)
    reserve_lot(lot, cold_charity_user)
    client.force_login(charity_user)

    response = client.post(reverse("lots:reserve", args=[lot.pk]), follow=True)
    assert "Lot déjà réservé" in response.content.decode()
    assert Reservation.objects.get(lot=lot).charity == cold_charity_user.organization
    with pytest.raises(LotAlreadyReserved):
        reserve_lot(lot, charity_user)


@pytest.mark.django_db
def test_f05_double_tap_keeps_a_single_reservation(client, merchant, make_lot, charity_user):
    lot = make_lot(merchant)
    client.force_login(charity_user)
    for _ in range(2):
        response = client.post(reverse("lots:reserve", args=[lot.pk]))
        assert response.url == reverse("lots:charity_reservations")
    assert Reservation.objects.filter(lot=lot).count() == 1


@pytest.mark.django_db
@pytest.mark.parametrize("storage", ["CHILLED", "FROZEN"])
def test_f05_cold_lot_is_refused_without_cold_vehicle(merchant, make_lot, charity_user, cold_charity_user, storage):
    lot = make_lot(merchant, storage_type=storage)
    with pytest.raises(ReservationError, match="véhicule frigorifique"):
        reserve_lot(lot, charity_user)
    lot.refresh_from_db()
    assert lot.status == LotStatus.AVAILABLE
    assert reserve_lot(lot, cold_charity_user).lot == lot


@pytest.mark.django_db
def test_f05_isothermal_bag_allows_chilled_but_not_frozen(merchant, make_lot, isothermal_charity_user):
    chilled, frozen = make_lot(merchant, storage_type="CHILLED"), make_lot(merchant, storage_type="FROZEN")
    assert reserve_lot(chilled, isothermal_charity_user).lot == chilled
    with pytest.raises(ReservationError, match="surgelé"):
        reserve_lot(frozen, isothermal_charity_user)
    frozen.refresh_from_db()
    assert frozen.status == LotStatus.AVAILABLE


@pytest.mark.django_db
def test_f05_lot_no_longer_available_is_refused(merchant, make_lot, charity_user):
    now = timezone.now()
    over = make_lot(merchant, pickup_start=now - timedelta(hours=3), pickup_end=now - timedelta(minutes=1))
    for lot in (over, make_lot(merchant, status="CANCELLED"), make_lot(merchant, status="COLLECTED")):
        with pytest.raises(ReservationError, match="plus disponible"):
            reserve_lot(lot, charity_user)
    assert not Reservation.objects.exists()


@pytest.mark.django_db
def test_f05_pending_charity_or_merchant_cannot_reserve(client, merchant, make_lot, make_org, make_user):
    lot = make_lot(merchant)
    pending = make_user("CHARITY", make_org(type="CHARITY", status="PENDING"))
    client.force_login(pending)
    assert client.post(reverse("lots:reserve", args=[lot.pk])).status_code == 403
    for user in (pending, merchant):
        with pytest.raises(ReservationError):
            reserve_lot(lot, user)


@pytest.mark.django_db
def test_f05_database_refuses_two_active_reservations(merchant, make_lot, charity_user, cold_charity_user):
    lot = make_lot(merchant)
    reserve_lot(lot, charity_user)
    with pytest.raises(IntegrityError), transaction.atomic():
        Reservation.objects.create(lot=lot, charity=cold_charity_user.organization, reserved_by=cold_charity_user)


@pytest.mark.django_db
def test_f05_reservation_requires_post(client, merchant, make_lot, charity_user):
    lot = make_lot(merchant)
    client.force_login(charity_user)
    assert client.get(reverse("lots:reserve", args=[lot.pk])).status_code == 405
    assert not Reservation.objects.exists()


@pytest.mark.django_db
def test_f05_reservations_of_another_charity_are_hidden(client, merchant, make_lot, charity_user, cold_charity_user):
    reserve_lot(make_lot(merchant, description="Brioches"), cold_charity_user)
    client.force_login(charity_user)
    assert "Brioches" not in client.get(reverse("lots:charity_reservations")).content.decode()
