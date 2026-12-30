"""F-10 / RG-09 : le commerce confirme la valeur quand le poids collecté diffère du poids déclaré."""

from decimal import Decimal

import pytest
from django.urls import reverse

from lots.services import ValueConfirmationError, collect_reservation, confirm_lot_value, reserve_lot


@pytest.fixture
def collected(merchant, make_lot, charity_user):
    """Lot de 6 kg déclaré à 45 €, dont le poids réel est donné en paramètre."""

    def _collect(weight="4"):
        lot = make_lot(merchant)
        return collect_reservation(reserve_lot(lot, charity_user), charity_user, Decimal(weight))

    return _collect


@pytest.mark.django_db
def test_f10_same_weight_needs_no_confirmation(client, merchant, collected):
    reservation = collected("6.000")
    assert reservation.attested_value_cents == 4500
    client.force_login(merchant)
    assert "Valeur à confirmer" not in client.get(reverse("lots:merchant_lot_list")).content.decode()
    with pytest.raises(ValueConfirmationError, match="pas à confirmer"):
        confirm_lot_value(reservation.lot, merchant, 1)


@pytest.mark.django_db
def test_f10_merchant_confirms_prorata_value(client, merchant, collected):
    reservation = collected("4")
    assert reservation.attested_value_cents is None
    client.force_login(merchant)
    url = reverse("lots:confirm_value", args=[reservation.lot_id])
    assert url in client.get(reverse("lots:merchant_lot_list")).content.decode()
    assert url in client.get(reverse("lots:merchant_lot_detail", args=[reservation.lot_id])).content.decode()
    assert 'value="30,00"' in client.get(url).content.decode()  # 45 € × 4 / 6

    content = client.post(url, {"value": "28,50"}, follow=True).content.decode()

    assert "Valeur à confirmer" not in content
    reservation.refresh_from_db()
    assert reservation.attested_value_cents == 2850
    assert reservation.lot.value_confirmed_by == merchant
    assert reservation.lot.declared_value_cents == 4500


@pytest.mark.django_db
def test_f10_prorata_is_rounded_to_nearest_cent(collected):
    assert collected("5.555").prorata_value_cents == 4166  # 4166,25
    assert collected("5.557").prorata_value_cents == 4168  # 4167,75


@pytest.mark.django_db
@pytest.mark.parametrize("value", ["", "-1", "beaucoup", "10,555"])
def test_f10_invalid_value_is_refused(client, merchant, collected, value):
    lot = collected().lot
    client.force_login(merchant)
    assert client.post(reverse("lots:confirm_value", args=[lot.pk]), {"value": value}).context["form"].errors
    lot.refresh_from_db()
    assert lot.confirmed_value_cents is None


@pytest.mark.django_db
def test_f10_only_the_donor_confirms(client, make_user, make_org, collected):
    lot = collected().lot
    other = make_user("MERCHANT", make_org(name="Primeur Bio d'Essonne"))
    client.force_login(other)
    assert client.post(reverse("lots:confirm_value", args=[lot.pk]), {"value": "10"}).status_code == 404
    with pytest.raises(ValueConfirmationError, match="Seul le commerce"):
        confirm_lot_value(lot, other, 1000)


@pytest.mark.django_db
def test_f10_uncollected_lot_has_no_value_to_confirm(client, merchant, make_lot):
    client.force_login(merchant)
    assert client.get(reverse("lots:confirm_value", args=[make_lot(merchant).pk])).status_code == 404


@pytest.mark.django_db
def test_f10_declaration_asks_for_cost_price(client, merchant):
    client.force_login(merchant)
    assert "Coût de revient" in client.get(reverse("lots:declare")).content.decode()
