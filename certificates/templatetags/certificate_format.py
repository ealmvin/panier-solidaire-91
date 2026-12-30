from django import template
from django.utils.formats import date_format, number_format

register = template.Library()


@register.filter
def kg(value) -> str:
    """Poids sans zéros inutiles, avec séparateur de milliers : 1240.500 → « 1 240,5 »."""
    return number_format(value.normalize(), use_l10n=True, force_grouping=True)


@register.filter
def long_date(value) -> str:
    """Date en toutes lettres avec l'ordinal français : « 1er septembre 2026 »."""
    return date_format(value, "j F Y").replace("1 ", "1er ", 1) if value.day == 1 else date_format(value, "j F Y")
