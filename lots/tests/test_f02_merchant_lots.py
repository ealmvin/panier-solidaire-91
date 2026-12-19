"""F-02 / US-05 : la gérante voit le statut de chacun de ses lots."""

import pytest
from django.urls import reverse

from lots.models import Reservation
from lots.services import transition


@pytest.mark.django_db
def test_f02_list_shows_own_lots_with_status(client, merchant, make_lot, make_user, make_org):
    mine = make_lot(merchant, description="Pain de la veille")
    other = make_user("MERCHANT", make_org(name="Supermarché Les Arcades", city="Évry"))
    make_lot(other, description="Yaourts")
    client.force_login(merchant)

    response = client.get(reverse("lots:merchant_lot_list"))
    assert list(response.context["lots"]) == [mine]
    content = response.content.decode()
    assert "Pain de la veille" in content and "Disponible" in content
    assert "Yaourts" not in content


@pytest.mark.django_db
def test_f02_reserved_lot_shows_charity(client, merchant, make_lot, charity_user):
    lot = make_lot(merchant)
    transition(lot, "RESERVED", charity_user)
    Reservation.objects.create(lot=lot, charity=charity_user.organization, reserved_by=charity_user)
    client.force_login(merchant)

    content = client.get(reverse("lots:merchant_lot_list")).content.decode()
    assert "Réservé par Accueil Fraternel de Corbeil" in content


@pytest.mark.django_db
def test_f02_detail_shows_history(client, merchant, make_lot):
    lot = make_lot(merchant)
    transition(lot, "CANCELLED", merchant)
    client.force_login(merchant)

    response = client.get(reverse("lots:merchant_lot_detail", args=[lot.pk]))
    assert response.status_code == 200
    assert [e.to_status for e in response.context["events"]] == ["CANCELLED"]


@pytest.mark.django_db
def test_f02_cannot_see_another_merchant_lot(client, merchant, make_lot, make_user, make_org):
    other = make_user("MERCHANT", make_org(name="Primeur Bio d'Essonne", city="Massy"))
    lot = make_lot(other)
    client.force_login(merchant)
    assert client.get(reverse("lots:merchant_lot_detail", args=[lot.pk])).status_code == 404


@pytest.mark.django_db
def test_f02_pending_merchant_sees_waiting_page(client, make_org, make_user):
    user = make_user("MERCHANT", make_org(status="PENDING"))
    client.force_login(user)
    response = client.get(reverse("accounts:home"), follow=True)
    assert response.status_code == 403
    assert "en attente" in response.content.decode()
