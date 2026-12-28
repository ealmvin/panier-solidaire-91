"""F-09 / US-08 : la coordination suit tous les lots du réseau, filtrés, avec leur historique."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone

from lots.services import collect_reservation, declare_lot, reserve_lot

URL = "lots:network_lot_list"


@pytest.fixture
def network(make_lot, merchant, make_user, make_org, charity_user, cold_charity_user):
    """Trois lots : pain collecté (hier), yaourts réservés (aujourd'hui), pommes disponibles (dans 3 jours)."""
    other = make_user("MERCHANT", make_org(name="Supermarché Les Arcades", city="Évry-Courcouronnes"))
    noon = timezone.localtime().replace(hour=12, minute=0, second=0, microsecond=0)
    late = timezone.now() + timedelta(days=4)

    def lot(user, name, days, **kw):
        return make_lot(user, description=name, pickup_start=noon + timedelta(days=days), pickup_end=late, **kw)

    bread, yogurt, apples = lot(merchant, "Pain", -1), lot(other, "Yaourts", 0), lot(other, "Pommes", 3)
    collect_reservation(reserve_lot(bread, charity_user), charity_user, Decimal("5"))
    reserve_lot(yogurt, cold_charity_user)
    return {"Pain": bread, "Yaourts": yogurt, "Pommes": apples}


def _names(client, **params):
    response = client.get(reverse(URL), params)
    return {lot.description for lot in response.context["page"]}


@pytest.mark.django_db
def test_f09_all_lots_are_visible(client, coordinator, network):
    client.force_login(coordinator)
    assert _names(client) == {"Pain", "Yaourts", "Pommes"}
    content = client.get(reverse(URL)).content.decode()
    assert "5 kg (réel)" in content and "Supermarché Les Arcades" in content


@pytest.mark.django_db
def test_f09_filters(client, coordinator, network, merchant, charity_user):
    client.force_login(coordinator)
    today = timezone.localdate()
    assert _names(client, status="COLLECTED") == {"Pain"}
    assert _names(client, merchant=merchant.organization_id) == {"Pain"}
    assert _names(client, charity=charity_user.organization_id) == {"Pain"}
    assert _names(client, date_from=today, date_to=today) == {"Yaourts"}
    assert _names(client, date_from=today) == {"Yaourts", "Pommes"}
    assert _names(client, status="AVAILABLE", merchant=merchant.organization_id) == set()


@pytest.mark.django_db
def test_f09_reversed_period_shows_an_error(client, coordinator, network):
    client.force_login(coordinator)
    response = client.get(reverse(URL), {"date_from": "2026-12-31", "date_to": "2026-12-01"})
    assert "après son début" in response.content.decode()
    assert response.context["page"].paginator.count == 0


@pytest.mark.django_db
def test_f09_detail_shows_full_history(client, coordinator, merchant, charity_user):
    now = timezone.now()
    lot = declare_lot(
        merchant,
        category="BAKERY",
        description="Pain",
        quantity=10,
        unit="PIECE",
        weight_kg=Decimal("5"),
        declared_value_cents=1000,
        storage_type="AMBIENT",
        expiry_type="BEST_BEFORE",
        expiry_date=timezone.localdate(),
        pickup_start=now,
        pickup_end=now + timedelta(hours=2),
    )
    collect_reservation(reserve_lot(lot, charity_user), charity_user, Decimal("4.5"))
    client.force_login(coordinator)

    response = client.get(reverse("lots:network_lot_detail", args=[lot.pk]))
    assert [event.to_status for event in response.context["events"]] == ["AVAILABLE", "RESERVED", "COLLECTED"]
    assert "Boulangerie Ferrier" in response.content.decode()


@pytest.mark.django_db
def test_f09_overdue_lot_is_flagged(client, coordinator, merchant, make_lot):
    now = timezone.now()
    make_lot(merchant, pickup_start=now - timedelta(hours=3), pickup_end=now - timedelta(hours=1))
    client.force_login(coordinator)
    assert "créneau terminé" in client.get(reverse(URL)).content.decode()


@pytest.mark.django_db
def test_f09_pages_keep_filters_and_query_count(client, coordinator, merchant, make_lot, django_assert_max_num_queries):
    for _ in range(51):
        make_lot(merchant)
    client.force_login(coordinator)
    with django_assert_max_num_queries(8):
        response = client.get(reverse(URL), {"status": "AVAILABLE"})
    assert len(response.context["page"]) == 50
    assert "?status=AVAILABLE&amp;page=2" in response.content.decode()
