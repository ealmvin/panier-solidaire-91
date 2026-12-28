"""F-12 / US-03 : connexion par e-mail et accès limité aux fonctions de son profil.

Le test d'accès refusé est généré pour chaque route de l'application (QR-05) :
une route ajoutée sans déclaration de profils fait échouer `test_f12_every_route_declares_access`.
"""

import pytest
from django.urls import URLPattern, URLResolver, get_resolver, reverse

from accounts.models import Role

PUBLIC_ROUTES = {"accounts:login", "organizations:register", "organizations:registration_done"}


def _iter_routes(patterns=None, namespace=""):
    for entry in patterns if patterns is not None else get_resolver().url_patterns:
        if isinstance(entry, URLResolver):
            ns = entry.namespace or ""
            if ns == "admin":
                continue
            yield from _iter_routes(entry.url_patterns, f"{namespace}{ns}:" if ns else namespace)
        elif isinstance(entry, URLPattern) and entry.name:
            yield f"{namespace}{entry.name}", entry


def _url(name, pattern):
    kwargs = {key: 999999 for key in pattern.pattern.converters}
    return reverse(name, kwargs=kwargs)


ROUTES = sorted(_iter_routes(), key=lambda item: item[0])
PROTECTED = [(name, pattern) for name, pattern in ROUTES if name not in PUBLIC_ROUTES]


def test_f12_every_route_declares_access():
    for name, pattern in ROUTES:
        callback = pattern.callback
        is_public = getattr(callback, "login_required", True) is False
        assert is_public == (name in PUBLIC_ROUTES), f"{name} : public non prévu ou vue publique non listée"
        if not is_public:
            assert getattr(callback, "allowed_roles", None), f"{name} ne déclare aucun profil autorisé"


@pytest.mark.django_db
@pytest.mark.parametrize(("name", "pattern"), PROTECTED, ids=[n for n, _ in PROTECTED])
def test_f12_anonymous_is_redirected_to_login(client, name, pattern):
    response = client.get(_url(name, pattern))
    assert response.status_code == 302
    assert response.url.startswith(reverse("accounts:login"))


@pytest.mark.django_db
@pytest.mark.parametrize(("name", "pattern"), PROTECTED, ids=[n for n, _ in PROTECTED])
@pytest.mark.parametrize("role", Role.values)
def test_f12_other_profiles_are_refused(client, make_user, merchant_org, charity_org, name, pattern, role):
    allowed = pattern.callback.allowed_roles
    if role in allowed:
        pytest.skip(f"{role} autorisé sur {name}")
    organization = {Role.MERCHANT: merchant_org, Role.CHARITY: charity_org}.get(role)
    client.force_login(make_user(role, organization))
    for method in (client.get, client.post):
        assert method(_url(name, pattern)).status_code == 403


@pytest.mark.django_db
def test_f12_login_with_email_and_password(client, merchant):
    response = client.post(reverse("accounts:login"), {"username": merchant.email, "password": "motdepasse-solide-91"})
    assert response.status_code == 302
    assert client.session["_auth_user_id"] == str(merchant.pk)


@pytest.mark.django_db
def test_f12_login_with_wrong_password_fails(client, merchant):
    response = client.post(reverse("accounts:login"), {"username": merchant.email, "password": "faux"})
    assert response.status_code == 200
    assert "_auth_user_id" not in client.session


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("role", "expected"),
    [(Role.CHARITY, "lots:available_lot_list"), (Role.COORDINATOR, "organizations:pending_list")],
)
def test_f12_home_redirects_to_profile_screen(client, make_user, charity_org, role, expected):
    user = make_user(role, charity_org if role == Role.CHARITY else None)
    client.force_login(user)
    response = client.get(reverse("accounts:home"))
    assert response.status_code == 302
    assert response.url == reverse(expected)


@pytest.mark.django_db
def test_f12_logout_requires_post(client, merchant):
    client.force_login(merchant)
    response = client.post(reverse("accounts:logout"))
    assert response.status_code == 302
    assert "_auth_user_id" not in client.session


@pytest.mark.django_db
def test_f12_login_email_is_case_insensitive(client, merchant):
    response = client.post(
        reverse("accounts:login"), {"username": merchant.email.upper(), "password": "motdepasse-solide-91"}
    )
    assert response.status_code == 302
