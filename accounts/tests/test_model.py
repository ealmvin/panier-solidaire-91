import pytest
from django.db import IntegrityError

from accounts.models import User


@pytest.mark.django_db
def test_coordinator_cannot_belong_to_an_organization(merchant_org):
    with pytest.raises(IntegrityError):
        User.objects.create_user(email="coord@exemple.fr", password="x", role="COORDINATOR", organization=merchant_org)


@pytest.mark.django_db
def test_merchant_must_belong_to_an_organization():
    with pytest.raises(IntegrityError):
        User.objects.create_user(email="com@exemple.fr", password="x", role="MERCHANT", organization=None)


@pytest.mark.django_db
def test_email_is_normalised_to_lowercase(merchant_org):
    user = User.objects.create_user(
        email="Gerante@Ferrier.FR", password="x", role="MERCHANT", organization=merchant_org
    )
    assert user.email == "gerante@ferrier.fr"
