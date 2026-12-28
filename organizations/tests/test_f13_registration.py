"""F-13 / US-01 : un commerce demande son inscription en ligne."""

import pytest
from django.core import mail
from django.urls import reverse

from accounts.models import User
from organizations.models import Organization, OrganizationStatus

URL = reverse("organizations:register")


def payload(**overrides):
    data = {
        "type": "MERCHANT",
        "name": "Boulangerie Ferrier",
        "address": "12 rue de la République",
        "postal_code": "91100",
        "city": "Corbeil-Essonnes",
        "phone": "01 60 12 34 56",
        "first_name": "Claire",
        "last_name": "Ferrier",
        "email": "Claire@Boulangerie-Ferrier.fr",
        "password1": "pain-de-la-veille-91",
        "password2": "pain-de-la-veille-91",
        "consent": "on",
    }
    data.update(overrides)
    return data


@pytest.mark.django_db
def test_f13_registration_page_is_public(client):
    assert client.get(URL).status_code == 200


@pytest.mark.django_db
def test_f13_registration_creates_pending_merchant_and_user(client, coordinator):
    response = client.post(URL, payload(), follow=False)

    assert response.status_code == 302
    assert response.url == reverse("organizations:registration_done")
    org = Organization.objects.get(name="Boulangerie Ferrier")
    assert org.status == OrganizationStatus.PENDING
    assert org.type == "MERCHANT"
    user = User.objects.get(organization=org)
    assert user.role == "MERCHANT"
    assert user.email == "claire@boulangerie-ferrier.fr"
    assert user.check_password("pain-de-la-veille-91")


@pytest.mark.django_db(transaction=True)
def test_f13_coordination_is_notified(client, coordinator):
    client.post(URL, payload())

    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == [coordinator.email]
    assert "Boulangerie Ferrier" in mail.outbox[0].subject


@pytest.mark.django_db
def test_f13_merchant_cold_transport_is_ignored(client):
    client.post(URL, payload(cold_transport="VEHICLE"))
    assert Organization.objects.get().cold_transport == "NONE"


@pytest.mark.django_db
@pytest.mark.parametrize("equipment", ["NONE", "ISOTHERMAL", "VEHICLE"])
def test_f13_charity_keeps_cold_transport(client, equipment):
    client.post(URL, payload(type="CHARITY", name="Le Relais Alimentaire de Grigny", cold_transport=equipment))
    assert Organization.objects.get().cold_transport == equipment
    assert User.objects.get().role == "CHARITY"


@pytest.mark.django_db
def test_f13_charity_must_answer_cold_transport(client):
    response = client.post(URL, payload(type="CHARITY"))
    assert "cold_transport" in response.context["form"].errors
    assert not Organization.objects.exists()


@pytest.mark.django_db
def test_f13_no_cold_transport_is_preselected(client):
    assert "checked" not in client.get(URL).content.decode()


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("postal_code", "9110"),
        ("phone", "12345"),
        ("password2", "autre-mot-de-passe-91"),
        ("password1", "court"),
        ("consent", ""),
    ],
)
def test_f13_invalid_input_creates_nothing(client, field, value):
    data = payload(**{field: value})
    if field == "password1":
        data["password2"] = value
    response = client.post(URL, data)
    assert response.status_code == 200
    assert not Organization.objects.exists()
    assert not User.objects.exists()


@pytest.mark.django_db
def test_f13_duplicate_email_is_refused(client, make_user, merchant_org):
    make_user("MERCHANT", merchant_org, email="claire@boulangerie-ferrier.fr")
    response = client.post(URL, payload())
    assert response.status_code == 200
    assert "existe déjà" in response.content.decode()
