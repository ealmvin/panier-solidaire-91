"""F-10 : montant en toutes lettres."""

import pytest

from certificates.words import amount_in_words, number_in_words


@pytest.mark.parametrize(
    ("number", "words"),
    [
        (0, "zéro"),
        (16, "seize"),
        (21, "vingt et un"),
        (70, "soixante-dix"),
        (71, "soixante et onze"),
        (77, "soixante-dix-sept"),
        (80, "quatre-vingts"),
        (81, "quatre-vingt-un"),
        (91, "quatre-vingt-onze"),
        (99, "quatre-vingt-dix-neuf"),
        (100, "cent"),
        (101, "cent un"),
        (200, "deux cents"),
        (280, "deux cent quatre-vingts"),
        (203, "deux cent trois"),
        (1000, "mille"),
        (1522, "mille cinq cent vingt-deux"),
        (80000, "quatre-vingt mille"),
        (200000, "deux cent mille"),
        (1000001, "un million un"),
        (200000000, "deux cents millions"),
    ],
)
def test_f10_number_in_words(number, words):
    assert number_in_words(number) == words


@pytest.mark.parametrize(
    ("cents", "words"),
    [
        (152200, "mille cinq cent vingt-deux euros"),
        (100, "un euro"),
        (0, "zéro euro"),
        (4501, "quarante-cinq euros et un centime"),
        (152250, "mille cinq cent vingt-deux euros et cinquante centimes"),
        (200000000, "deux millions d'euros"),
    ],
)
def test_f10_amount_in_words(cents, words):
    assert amount_in_words(cents) == words


@pytest.mark.parametrize("number", [-1, 1_000_000_000])
def test_f10_number_out_of_range(number):
    with pytest.raises(ValueError, match="hors limites"):
        number_in_words(number)
