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
