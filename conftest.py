from datetime import timedelta
from decimal import Decimal

import pytest


@pytest.fixture
def make_org(db):
    from organizations.models import Organization, OrganizationStatus, OrganizationType

    def _make(name="Boulangerie Ferrier", type=OrganizationType.MERCHANT, status=OrganizationStatus.APPROVED, **kw):
        defaults = dict(
            address="12 rue de la République", postal_code="91100", city="Corbeil-Essonnes", phone="0160000000"
        )
        defaults.update(kw)
        return Organization.objects.create(name=name, type=type, status=status, **defaults)

    return _make


@pytest.fixture
def make_user(db):
    from accounts.models import User

    counter = {"n": 0}

    def _make(role, organization=None, **kw):
        counter["n"] += 1
        email = kw.pop("email", f"user{counter['n']}@exemple.fr")
        return User.objects.create_user(
            email=email, password="motdepasse-solide-91", role=role, organization=organization, **kw
        )

    return _make


@pytest.fixture
def merchant_org(make_org):
    return make_org()


@pytest.fixture
def charity_org(make_org):
    from organizations.models import OrganizationType

    return make_org(name="Accueil Fraternel de Corbeil", type=OrganizationType.CHARITY)


@pytest.fixture
def cold_charity_org(make_org):
    from organizations.models import OrganizationType

    return make_org(
        name="Le Relais Alimentaire de Grigny", type=OrganizationType.CHARITY, city="Grigny", cold_transport="VEHICLE"
    )


@pytest.fixture
def isothermal_charity_user(make_org, make_user):
    return make_user(
        "CHARITY", make_org(name="Épicerie solidaire du Champtier", type="CHARITY", cold_transport="ISOTHERMAL")
    )


@pytest.fixture
def merchant(make_user, merchant_org):
    return make_user("MERCHANT", merchant_org)


@pytest.fixture
def charity_user(make_user, charity_org):
    return make_user("CHARITY", charity_org)


@pytest.fixture
def cold_charity_user(make_user, cold_charity_org):
    return make_user("CHARITY", cold_charity_org)


@pytest.fixture
def coordinator(make_user):
    return make_user("COORDINATOR", None, first_name="Hélène", last_name="Vasseur")


@pytest.fixture
def make_lot(db):
    from django.utils import timezone

    from lots.models import Lot

    def _make(merchant_user, **kw):
        now = timezone.now()
        defaults = dict(
            merchant=merchant_user.organization,
            created_by=merchant_user,
            category="BAKERY",
            description="Pain de la veille",
            quantity=20,
            unit="PIECE",
            weight_kg=Decimal("6.000"),
            declared_value_cents=4500,
            storage_type="AMBIENT",
            expiry_type="BEST_BEFORE",
            expiry_date=(now + timedelta(days=2)).date(),
            pickup_start=now + timedelta(hours=1),
            pickup_end=now + timedelta(hours=3),
        )
        defaults.update(kw)
        return Lot.objects.create(**defaults)

    return _make
