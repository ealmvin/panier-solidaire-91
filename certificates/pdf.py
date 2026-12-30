"""Rendu PDF de l'attestation avec WeasyPrint (P3, §3.5)."""

from django.conf import settings
from django.template.loader import render_to_string

from .words import amount_in_words


class PdfUnavailable(Exception):
    """La bibliothèque système Pango, nécessaire à WeasyPrint, est absente."""


def _no_external_resource(url, *args, **kwargs):
    raise ValueError(f"Ressource externe refusée dans l'attestation : {url}")


def render_certificate(certificate, lines, replaced_numbers) -> bytes:
    # Import tardif : sans Pango, le reste de l'application doit continuer à démarrer.
    try:
        from weasyprint import HTML
    except OSError as error:
        raise PdfUnavailable("Le PDF ne peut pas être produit : la bibliothèque Pango n'est pas installée.") from error

    html = render_to_string(
        "certificates/pdf.html",
        {
            "certificate": certificate,
            "merchant": certificate.merchant,
            "lines": lines,
            "association": settings.ASSOCIATION,
            "total_in_words": amount_in_words(certificate.total_value_cents),
            "replaced_numbers": replaced_numbers,
        },
    )
    # PDF/UA : document balisé, lisible par un lecteur d'écran (QR-09).
    return HTML(string=html, url_fetcher=_no_external_resource).write_pdf(pdf_variant="pdf/ua-1")
