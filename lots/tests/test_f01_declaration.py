"""F-01 / US-04 : un commerce déclare un lot en trois écrans au plus."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone

from lots.models import Lot, LotEvent, LotStatus
from lots.services import LotValidationError, declare_lot, last_lot_initial

FMT = "%Y-%m-%dT%H:%M"


def _local(dt):
    return timezone.localtime(dt).strftime(FMT)


def step_data(overrides=None):
    now = timezone.now()
    data = {
        1: {
            "category": "BAKERY",
            "description": "Pain de la veille",
            "quantity": "25",
            "unit": "PIECE",
            "weight_kg": "7.5",
            "declared_value": "37.50",
        },
        2: {"storage_type": "AMBIENT", "expiry_type": "BEST_BEFORE", "expiry_date": (now + timedelta(days=3)).date()},
        3: {"pickup_start": _local(now + timedelta(hours=1)), "pickup_end": _local(now + timedelta(hours=3))},
    }
    for step, values in (overrides or {}).items():
        data[step].update(values)
    return data


def post_steps(client, data):
    client.get(reverse("lots:declare"))
    client.post(reverse("lots:declare"), data[1])
    client.post(reverse("lots:declare_step", args=[2]), data[2])
    return client.post(reverse("lots:declare_step", args=[3]), data[3])


@pytest.mark.django_db
def test_f01_declare_lot_in_three_validations(client, merchant):
    client.force_login(merchant)
    response = post_steps(client, step_data())

    assert response.status_code == 302
    assert response.url == reverse("lots:merchant_lot_list")
    lot = Lot.objects.get()
    assert lot.status == LotStatus.AVAILABLE
    assert lot.merchant == merchant.organization
    assert lot.declared_value_cents == 3750
    assert lot.weight_kg == Decimal("7.5")
    event = LotEvent.objects.get(lot=lot)
    assert (event.from_status, event.to_status, event.actor) == ("", LotStatus.AVAILABLE, merchant)


@pytest.mark.django_db
def test_f01_pickup_ending_after_use_by_date_is_refused(client, merchant):
    client.force_login(merchant)
    now = timezone.now()
    data = step_data(
        {
            2: {"storage_type": "CHILLED", "expiry_type": "USE_BY", "expiry_date": timezone.localdate()},
            3: {
                "pickup_start": _local(now + timedelta(days=1)),
                "pickup_end": _local(now + timedelta(days=1, hours=2)),
            },
        }
    )
    response = post_steps(client, data)

    assert response.status_code == 200
    assert "après la DLC" in response.content.decode()
    assert not Lot.objects.exists()


@pytest.mark.django_db
def test_f01_best_before_date_may_be_passed(merchant):
    now = timezone.now()
    lot = declare_lot(
        merchant,
        category="DRY_GROCERY",
        description="Pâtes",
        quantity=10,
        unit="BAG",
        weight_kg=Decimal("5"),
        declared_value_cents=1000,
        storage_type="AMBIENT",
        expiry_type="BEST_BEFORE",
        expiry_date=timezone.localdate() - timedelta(days=1),
        pickup_start=now + timedelta(hours=1),
        pickup_end=now + timedelta(hours=2),
    )
    assert lot.status == LotStatus.AVAILABLE


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("start_h", "end_h", "message"),
    [(3, 1, "après son début"), (-3, -1, "déjà terminé")],
)
def test_f01_invalid_pickup_window_is_refused(client, merchant, start_h, end_h, message):
    client.force_login(merchant)
    now = timezone.now()
    data = step_data(
        {
            3: {
                "pickup_start": _local(now + timedelta(hours=start_h)),
                "pickup_end": _local(now + timedelta(hours=end_h)),
            }
        }
    )
    response = post_steps(client, data)
    assert message in response.content.decode()
    assert not Lot.objects.exists()


@pytest.mark.django_db
def test_f01_pending_organization_cannot_declare(client, make_org, make_user):
    user = make_user("MERCHANT", make_org(status="PENDING"))
    client.force_login(user)

    response = client.post(reverse("lots:declare"), step_data()[1])
    assert response.status_code == 403
    with pytest.raises(LotValidationError):
        declare_lot(user, **{})
    assert not Lot.objects.exists()


@pytest.mark.django_db
def test_f01_step_cannot_be_skipped(client, merchant):
    client.force_login(merchant)
    client.get(reverse("lots:declare"))
    response = client.get(reverse("lots:declare_step", args=[3]))
    assert response.status_code == 302
    assert response.url == reverse("lots:declare")


@pytest.mark.django_db
def test_f01_form_is_prefilled_from_last_lot(client, merchant, make_lot):
    make_lot(merchant, description="Viennoiseries", category="BAKERY", quantity=12, declared_value_cents=4500)
    client.force_login(merchant)

    response = client.get(reverse("lots:declare"))
    form = response.context["form"]
    assert form.initial["description"] == "Viennoiseries"
    assert form.initial["quantity"] == 12
    assert form.initial["declared_value"] == Decimal("45")


@pytest.mark.django_db
def test_f01_prefilled_pickup_is_in_the_future(merchant, make_lot):
    now = timezone.now()
    make_lot(merchant, pickup_start=now - timedelta(days=2, hours=3), pickup_end=now - timedelta(days=2, hours=1))
    initial = last_lot_initial(merchant.organization)
    assert initial["pickup_end"] > now
    assert initial["pickup_end"] - initial["pickup_start"] == timedelta(hours=2)


@pytest.mark.django_db
def test_f01_no_prefill_without_previous_lot(merchant):
    assert last_lot_initial(merchant.organization) == {}


@pytest.mark.django_db
def test_f01_summary_keeps_celsius_unit(client, merchant):
    """B-03 : le récapitulatif affichait « 0 à 4 °c » (unité mise en minuscules avec le libellé)."""
    client.force_login(merchant)
    data = step_data({2: {"storage_type": "CHILLED"}})
    client.get(reverse("lots:declare"))
    client.post(reverse("lots:declare"), data[1])
    client.post(reverse("lots:declare_step", args=[2]), data[2])
    content = client.get(reverse("lots:declare_step", args=[3])).content.decode()
    assert "réfrigérée (0 à 4 °C)" in content


@pytest.mark.django_db
def test_f01_summary_uses_decimal_comma(client, merchant):
    """B-06 : le récapitulatif affichait « 7.5 kg » et un prix avec un point, à l'anglaise."""
    client.force_login(merchant)
    data = step_data({1: {"weight_kg": "7.500", "declared_value": "45.5"}})
    client.get(reverse("lots:declare"))
    client.post(reverse("lots:declare"), data[1])
    client.post(reverse("lots:declare_step", args=[2]), data[2])
    content = client.get(reverse("lots:declare_step", args=[3])).content.decode()
    assert "7,5 kg · 45,50 €" in content


@pytest.mark.django_db
@pytest.mark.parametrize("step", [0, 4])
def test_f01_unknown_step_is_not_found(client, merchant, step):
    """B-07 : /commerce/lots/nouveau/0/ provoquait une erreur 500 (KeyError)."""
    client.force_login(merchant)
    assert client.get(reverse("lots:declare_step", args=[step])).status_code == 404
