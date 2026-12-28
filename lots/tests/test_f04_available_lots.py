"""F-04 / US-05 : une association voit les lots disponibles compatibles avec son équipement."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

URL = "lots:available_lot_list"


def _descriptions(response):
    return [lot.description for lot in response.context["lots"]]


@pytest.mark.django_db
def test_f04_without_cold_vehicle_no_chilled_or_frozen_lot(client, merchant, make_lot, charity_user):
    make_lot(merchant, description="Pain", storage_type="AMBIENT")
    make_lot(merchant, description="Yaourts", storage_type="CHILLED")
    make_lot(merchant, description="Poisson surgelé", storage_type="FROZEN")
    client.force_login(charity_user)

    response = client.get(reverse(URL))
    assert _descriptions(response) == ["Pain"]
    assert "pas d'équipement pour le froid" in response.content.decode()


@pytest.mark.django_db
def test_f04_with_cold_vehicle_all_storage_types(client, merchant, make_lot, cold_charity_user):
    for storage in ("AMBIENT", "CHILLED", "FROZEN"):
        make_lot(merchant, description=storage, storage_type=storage)
    client.force_login(cold_charity_user)

    response = client.get(reverse(URL))
    assert sorted(_descriptions(response)) == ["AMBIENT", "CHILLED", "FROZEN"]
    assert "pas d'équipement pour le froid" not in response.content.decode()


@pytest.mark.django_db
def test_f04_with_isothermal_bag_no_frozen_lot(client, merchant, make_lot, isothermal_charity_user):
    for storage in ("AMBIENT", "CHILLED", "FROZEN"):
        make_lot(merchant, description=storage, storage_type=storage)
    client.force_login(isothermal_charity_user)

    response = client.get(reverse(URL))
    assert sorted(_descriptions(response)) == ["AMBIENT", "CHILLED"]
    assert "lots surgelés ne vous sont pas proposés" in response.content.decode()


@pytest.mark.django_db
def test_f04_sorted_by_pickup_end(client, merchant, make_lot, charity_user):
    now = timezone.now()
    for name, hours in (("tard", 9), ("tôt", 2), ("milieu", 5)):
        make_lot(merchant, description=name, pickup_start=now, pickup_end=now + timedelta(hours=hours))
    client.force_login(charity_user)
    assert _descriptions(client.get(reverse(URL))) == ["tôt", "milieu", "tard"]


@pytest.mark.django_db
def test_f04_only_available_lots_with_open_pickup(client, merchant, make_lot, charity_user):
    now = timezone.now()
    for status in ("RESERVED", "COLLECTED", "NOT_COLLECTED", "EXPIRED", "CANCELLED"):
        make_lot(merchant, description=status, status=status)
    make_lot(
        merchant, description="terminé", pickup_start=now - timedelta(hours=3), pickup_end=now - timedelta(minutes=1)
    )
    client.force_login(charity_user)

    response = client.get(reverse(URL))
    assert _descriptions(response) == []
    assert "Aucun lot disponible" in response.content.decode()


@pytest.mark.django_db
def test_f04_pending_charity_sees_waiting_page(client, make_org, make_user):
    client.force_login(make_user("CHARITY", make_org(type="CHARITY", status="PENDING")))
    response = client.get(reverse("accounts:home"), follow=True)
    assert response.status_code == 403
    assert "en attente" in response.content.decode()
