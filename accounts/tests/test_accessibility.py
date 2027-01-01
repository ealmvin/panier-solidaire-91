"""T-03 / QR-09 : défauts d'accessibilité trouvés pendant le contrôle RGAA."""

import re

import pytest
from django.conf import settings
from django.urls import reverse
from django.utils import timezone

CSS = (settings.BASE_DIR / "static/css/app.css").read_text()


@pytest.mark.django_db
def test_t03_narrow_screen_keeps_content_inside(client, coordinator, merchant):
    """B-09 : à 320 px, le tableau des décisions et la fiche d'inscription débordaient (RGAA 10.11)."""
    organization = merchant.organization
    organization.reviewed_at, organization.reviewed_by = timezone.now(), coordinator
    organization.save()
    client.force_login(coordinator)
    content = client.get(reverse("organizations:pending_list")).content.decode()
    assert re.search(r'class="table-scroll"[^>]*>\s*<table', content)
    assert "overflow-wrap: anywhere" in re.search(r"dl\.summary dd \{([^}]*)\}", CSS).group(1)


def _luminance(color):
    channels = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a, b):
    high, low = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def _outline_color(selector):
    declaration = re.search(rf"^{re.escape(selector)} \{{[^}}]*outline[^:]*:[^;}}]*?(#\w+|var\(--\w+\))", CSS, re.M)
    color = declaration.group(1)
    if color.startswith("var"):
        color = re.search(rf"{color[4:-1]}: (#\w+)", CSS).group(1)
    return color if len(color) == 7 else "#" + "".join(c * 2 for c in color[1:])


@pytest.mark.parametrize(
    ("selector", "background"),
    [(":focus-visible", "#ffffff"), (":focus-visible", "#f7f7f4"), (".site-header :focus-visible", "#1f6f43")],
)
def test_t03_focus_ring_is_visible(selector, background):
    """B-10 : le contour jaune du focus n'avait que 2:1 de contraste sur fond clair, il en faut 3 (RGAA 10.7)."""
    assert _contrast(_outline_color(selector), background) >= 3


@pytest.mark.django_db
def test_t03_login_errors_are_linked_and_true(client, merchant):
    """B-11 : erreurs de connexion non reliées aux champs, et message qui disait l'e-mail sensible à la casse."""
    url = reverse("accounts:login")
    empty = client.post(url, {"username": "", "password": ""}).content.decode()
    for name in ("username", "password"):
        tag = re.search(rf'<input[^>]*name="{name}"[^>]*>', empty).group()
        assert 'aria-invalid="true"' in tag
        assert f'aria-describedby="id_{name}_error"' in tag
        assert f'id="id_{name}_error"' in empty
    wrong = client.post(url, {"username": merchant.email, "password": "faux"}).content.decode()
    assert "sensible à la casse" not in wrong
    assert "Adresse e-mail ou mot de passe incorrect." in wrong


@pytest.mark.django_db
def test_t03_error_is_announced_in_page_title(client):
    url = reverse("organizations:register")
    assert "<title>Demander l'inscription" in client.get(url).content.decode()
    assert "<title>Erreur : Demander l'inscription" in client.post(url, {"type": ""}).content.decode()


@pytest.mark.django_db
def test_t03_personal_fields_can_be_autofilled(client):
    content = client.get(reverse("organizations:register")).content.decode()
    for name, value in {"first_name": "given-name", "last_name": "family-name", "email": "email"}.items():
        tag = re.search(rf'<input[^>]*name="{name}"[^>]*>', content).group()
        assert f'autocomplete="{value}"' in tag
