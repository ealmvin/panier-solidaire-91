"""F-10 : la coordination complète les mentions du commerce exigées sur l'attestation."""

import pytest
from django.urls import reverse

DATA = {
    "name": "Boulangerie Ferrier",
    "legal_form": "SARL",
    "registration_number": "123 456 789 00012",
    "address": "12 rue de la République",
    "postal_code": "91100",
    "city": "Corbeil-Essonnes",
}


@pytest.fixture
def url(client, coordinator, merchant_org):
    client.force_login(coordinator)
    return reverse("organizations:donor_identity", args=[merchant_org.pk])


@pytest.mark.django_db
def test_f10_siren_is_deduced_from_siret(client, url, merchant_org):
    assert merchant_org.siren == ""
    client.post(url, DATA)
    merchant_org.refresh_from_db()
    assert merchant_org.legal_form == "SARL"
    assert merchant_org.siren == "123456789"


@pytest.mark.django_db
@pytest.mark.parametrize("field", ["legal_form", "registration_number", "address"])
def test_f10_donor_mentions_are_required(client, url, field):
    assert field in client.post(url, {**DATA, field: ""}).context["form"].errors


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("target", "followed"), [("/coordination/lots/", True), ("https://exemple.org/", False), ("//exemple.org", False)]
)
def test_f10_return_link_stays_on_the_site(client, url, target, followed):
    response = client.post(f"{url}?next={target}", DATA)
    assert (response.url == target) is followed


@pytest.mark.django_db
def test_f10_charity_has_no_donor_identity(client, url, charity_org):
    assert client.get(reverse("organizations:donor_identity", args=[charity_org.pk])).status_code == 404
