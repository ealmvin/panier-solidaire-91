from django.contrib import messages
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.access import roles_allowed
from accounts.models import Role

from .forms import CancelForm, CertificateForm
from .models import DonationCertificate
from .services import CertificateError, cancel_certificate, issue_certificate, prepare_draft

CERTIFICATES_PER_PAGE = 50


def _certificates():
    """Attestations sans leur PDF, chargé seulement au téléchargement."""
    return DonationCertificate.objects.defer("pdf").select_related("merchant", "issued_by", "cancelled_by")


@roles_allowed(Role.COORDINATOR)
def certificate_list(request):
    """F-10 : attestations émises et annulées, la plus récente d'abord."""
    page = Paginator(_certificates(), CERTIFICATES_PER_PAGE).get_page(request.GET.get("page"))
    return render(request, "certificates/list.html", {"page": page})


@roles_allowed(Role.COORDINATOR)
def issue(request):
    """F-10 / UC-COORD-03 : vérifier les lots d'un commerce sur une période, puis émettre l'attestation."""
    data = request.POST if request.method == "POST" else request.GET
    form = CertificateForm(data or None)
    draft = None
    if form.is_valid():
        period = (form.cleaned_data["merchant"], form.cleaned_data["period_start"], form.cleaned_data["period_end"])
        if request.method == "POST":
            try:
                certificate = issue_certificate(*period, request.user)
            except CertificateError as error:
                messages.error(request, str(error))
            else:
                messages.success(request, f"Attestation {certificate.number} émise.")
                return redirect("certificates:detail", pk=certificate.pk)
        draft = prepare_draft(*period)
    return render(request, "certificates/issue.html", {"form": form, "draft": draft})


def _render_detail(request, certificate, form):
    context = {
        "certificate": certificate,
        "lines": certificate.lines.all(),
        "replaces": certificate.replaces.defer("pdf"),
        "form": form,
    }
    return render(request, "certificates/detail.html", context)


@roles_allowed(Role.COORDINATOR)
def detail(request, pk):
    return _render_detail(request, get_object_or_404(_certificates(), pk=pk), CancelForm())


@roles_allowed(Role.COORDINATOR)
def download(request, pk):
    """PDF archivé à l'émission, servi à l'identique."""
    certificate = get_object_or_404(DonationCertificate, pk=pk)
    return HttpResponse(
        bytes(certificate.pdf),
        content_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="attestation-{certificate.number}.pdf"'},
    )


@roles_allowed(Role.COORDINATOR)
@require_POST
def cancel(request, pk):
    """RG-10 : annuler une attestation erronée, avec un motif."""
    certificate = get_object_or_404(_certificates(), pk=pk)
    form = CancelForm(request.POST)
    if not form.is_valid():
        return _render_detail(request, certificate, form)
    try:
        cancel_certificate(certificate, request.user, form.cleaned_data["reason"])
    except CertificateError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, f"Attestation {certificate.number} annulée. Vous pouvez émettre la nouvelle.")
    return redirect("certificates:detail", pk=pk)
