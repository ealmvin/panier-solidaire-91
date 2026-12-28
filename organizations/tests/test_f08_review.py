"""F-08 / US-02 : la coordination valide ou refuse les inscriptions en attente."""

import pytest
from django.core import mail
from django.urls import reverse
from django.utils import timezone

from organizations.models import OrganizationStatus


@pytest.fixture
def pending_org(make_org, make_user):
    org = make_org(name="Primeur Bio d'Essonne", status=OrganizationStatus.PENDING, city="Massy")
    make_user("MERCHANT", org, email="primeur@exemple.fr")
    return org


@pytest.mark.django_db
def test_f08_pending_list_shows_only_pending(client, coordinator, pending_org, merchant_org):
    client.force_login(coordinator)
    response = client.get(reverse("organizations:pending_list"))
    assert response.status_code == 200
    assert list(response.context["pending"]) == [pending_org]


@pytest.mark.django_db(transaction=True)
def test_f08_approve_is_traced_and_notified(client, coordinator, pending_org):
    client.force_login(coordinator)
    response = client.post(reverse("organizations:review", args=[pending_org.pk]), {"decision": "approve"})

    assert response.status_code == 302
    pending_org.refresh_from_db()
    assert pending_org.status == OrganizationStatus.APPROVED
    assert pending_org.reviewed_by == coordinator
    assert pending_org.reviewed_at is not None
    assert mail.outbox[-1].to == ["primeur@exemple.fr"]
    assert "validée" in mail.outbox[-1].subject


@pytest.mark.django_db
def test_f08_reject_requires_reason(client, coordinator, pending_org):
    client.force_login(coordinator)
    response = client.post(reverse("organizations:review", args=[pending_org.pk]), {"decision": "reject", "reason": ""})
    assert response.status_code == 200
    pending_org.refresh_from_db()
    assert pending_org.status == OrganizationStatus.PENDING


@pytest.mark.django_db
def test_f08_reject_with_reason(client, coordinator, pending_org):
    client.force_login(coordinator)
    client.post(
        reverse("organizations:review", args=[pending_org.pk]),
        {"decision": "reject", "reason": "Hors du département"},
    )
    pending_org.refresh_from_db()
    assert pending_org.status == OrganizationStatus.REJECTED
    assert pending_org.rejection_reason == "Hors du département"
    assert pending_org.reviewed_by == coordinator


@pytest.mark.django_db
@pytest.mark.parametrize(("number", "shown"), [("W913001234", "W913001234"), ("", "Non renseigné")])
def test_f08_review_shows_registration_number(client, coordinator, pending_org, number, shown):
    pending_org.registration_number = number
    pending_org.save()
    client.force_login(coordinator)
    assert shown in client.get(reverse("organizations:review", args=[pending_org.pk])).content.decode()


@pytest.mark.django_db
def test_f08_already_reviewed_cannot_be_reviewed_again(client, coordinator, merchant_org):
    client.force_login(coordinator)
    response = client.post(
        reverse("organizations:review", args=[merchant_org.pk]), {"decision": "reject", "reason": "x"}, follow=True
    )
    merchant_org.refresh_from_db()
    assert merchant_org.status == OrganizationStatus.APPROVED
    assert "déjà été traitée" in response.content.decode()


@pytest.mark.django_db
def test_f08_merchant_cannot_review(client, merchant, pending_org):
    client.force_login(merchant)
    response = client.post(reverse("organizations:review", args=[pending_org.pk]), {"decision": "approve"})
    assert response.status_code == 403
    pending_org.refresh_from_db()
    assert pending_org.status == OrganizationStatus.PENDING


@pytest.mark.django_db
@pytest.mark.parametrize("route", ["organizations:pending_list", "lots:network_lot_list"])
def test_f08_table_caption_stays_outside_columns(client, coordinator, merchant, make_lot, route):
    """B-04 : `.helptext` impose display: block, la légende se retrouvait dans la première colonne du tableau."""
    make_lot(merchant)
    merchant.organization.reviewed_at = timezone.now()
    merchant.organization.reviewed_by = coordinator
    merchant.organization.save()
    client.force_login(coordinator)
    content = client.get(reverse(route)).content.decode()
    assert "<caption" in content
    assert 'caption class="helptext"' not in content
