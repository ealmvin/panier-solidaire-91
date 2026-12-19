"""Service de transition des lots (P3, §3.3) – socle T-01."""

import pytest

from lots.models import LotEvent, LotStatus
from lots.services import ALLOWED_TRANSITIONS, InvalidTransition, record_creation, transition

S = LotStatus


@pytest.mark.django_db
def test_transition_creates_lot_event(merchant, make_lot):
    lot = make_lot(merchant)
    transition(lot, S.CANCELLED, merchant)

    lot.refresh_from_db()
    assert lot.status == S.CANCELLED
    event = LotEvent.objects.get(lot=lot)
    assert (event.from_status, event.to_status, event.actor) == (S.AVAILABLE, S.CANCELLED, merchant)


@pytest.mark.django_db
def test_record_creation_traces_birth(merchant, make_lot):
    lot = make_lot(merchant)
    event = record_creation(lot, merchant)
    assert (event.from_status, event.to_status) == ("", S.AVAILABLE)


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("from_status", "to_status"),
    [
        (S.AVAILABLE, S.COLLECTED),
        (S.AVAILABLE, S.NOT_COLLECTED),
        (S.COLLECTED, S.AVAILABLE),
        (S.CANCELLED, S.AVAILABLE),
        (S.EXPIRED, S.RESERVED),
    ],
)
def test_transition_absent_from_table_raises(merchant, make_lot, from_status, to_status):
    lot = make_lot(merchant, status=from_status)
    with pytest.raises(InvalidTransition):
        transition(lot, to_status, merchant)
    lot.refresh_from_db()
    assert lot.status == from_status
    assert not LotEvent.objects.filter(lot=lot).exists()


def test_final_statuses_have_no_outgoing_transition():
    for final in (S.COLLECTED, S.NOT_COLLECTED, S.EXPIRED, S.CANCELLED):
        assert ALLOWED_TRANSITIONS[final] == frozenset()


def test_every_status_is_in_the_table():
    assert set(ALLOWED_TRANSITIONS) == set(S.values)
