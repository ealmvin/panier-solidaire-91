"""T-04 : données de démonstration du README."""

import pytest
from django.core.management import CommandError, call_command

from accounts.models import User
from lots.models import Lot


@pytest.mark.django_db
def test_t04_demo_lots_cover_each_status_once(settings):
    settings.DEBUG = True
    for _ in range(2):
        call_command("seed_demo", "--lots", verbosity=0)
    assert sorted(Lot.objects.values_list("status", flat=True)) == ["AVAILABLE", "AVAILABLE", "COLLECTED", "RESERVED"]
    assert User.objects.count() == 7


@pytest.mark.django_db
def test_t04_demo_data_is_refused_in_production(settings):
    settings.DEBUG = False
    with pytest.raises(CommandError):
        call_command("seed_demo", "--lots")
