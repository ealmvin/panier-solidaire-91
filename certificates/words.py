"""Montant en toutes lettres, mention du reçu fiscal (F-10)."""

UNITS = [
    "zéro",
    "un",
    "deux",
    "trois",
    "quatre",
    "cinq",
    "six",
    "sept",
    "huit",
    "neuf",
    "dix",
    "onze",
    "douze",
    "treize",
    "quatorze",
    "quinze",
    "seize",
    "dix-sept",
    "dix-huit",
    "dix-neuf",
]
TENS = {2: "vingt", 3: "trente", 4: "quarante", 5: "cinquante", 6: "soixante", 8: "quatre-vingt"}


def _below_hundred(n: int) -> str:
    if n < 20:
        return UNITS[n]
    ten, unit = divmod(n, 10)
    if ten in (7, 9):  # soixante-dix, quatre-vingt-dix
        ten, unit = ten - 1, unit + 10
    if unit == 0:
        return TENS[ten] + ("s" if ten == 8 else "")
    if unit in (1, 11) and ten != 8:
        return f"{TENS[ten]} et {UNITS[unit]}"
    return f"{TENS[ten]}-{UNITS[unit]}"


def _below_thousand(n: int) -> str:
    hundreds, rest = divmod(n, 100)
    if hundreds == 0:
        return _below_hundred(rest)
    prefix = "cent" if hundreds == 1 else f"{UNITS[hundreds]} cent"
    if rest == 0:
        return prefix + ("s" if hundreds > 1 else "")
    return f"{prefix} {_below_hundred(rest)}"


def number_in_words(n: int) -> str:
    """Entier de 0 à 999 999 999 en français, orthographe traditionnelle."""
    if not 0 <= n < 1_000_000_000:
        raise ValueError(f"Nombre hors limites : {n}")
    if n == 0:
        return UNITS[0]
    millions, rest = divmod(n, 1_000_000)
    thousands, rest = divmod(rest, 1000)
    parts = []
    if millions:
        parts.append(f"{_below_thousand(millions)} million{'s' if millions > 1 else ''}")
    if thousands:
        # « mille » est invariable, et « cent » et « vingt » ne prennent pas de s devant lui.
        count = _below_thousand(thousands)
        if count.endswith(("cents", "vingts")):
            count = count[:-1]
        parts.append("mille" if thousands == 1 else f"{count} mille")
    if rest:
        parts.append(_below_thousand(rest))
    return " ".join(parts)


def amount_in_words(cents: int) -> str:
    """1 522,50 € → « mille cinq cent vingt-deux euros et cinquante centimes »."""
    euros, rest = divmod(cents, 100)
    link = " d'" if euros and euros % 1_000_000 == 0 else " "
    text = f"{number_in_words(euros)}{link}euro{'s' if euros > 1 else ''}"
    if rest:
        text += f" et {number_in_words(rest)} centime{'s' if rest > 1 else ''}"
    return text
