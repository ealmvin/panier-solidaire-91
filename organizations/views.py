from django.contrib import messages
from django.contrib.auth.decorators import login_not_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme

from accounts.access import roles_allowed
from accounts.models import Role

from .forms import DonorIdentityForm, RegistrationForm, ReviewForm
from .models import Organization, OrganizationStatus, OrganizationType
from .services import AlreadyReviewed, register_organization, review_organization


@login_not_required
def register(request):
    """F-13 / UC-ALL-02 : demander son inscription."""
    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        register_organization(
            form.save(commit=False),
            email=data["email"],
            password=data["password1"],
            first_name=data["first_name"],
            last_name=data["last_name"],
            phone=data["phone"],
        )
        return redirect("organizations:registration_done")
    return render(request, "organizations/register.html", {"form": form})


@login_not_required
def registration_done(request):
    return render(request, "organizations/registration_done.html")


@roles_allowed(Role.COORDINATOR)
def pending_list(request):
    """F-08 / UC-COORD-01 : file des inscriptions en attente, les plus anciennes d'abord."""
    pending = Organization.objects.filter(status=OrganizationStatus.PENDING).order_by("created_at")
    recent = (
        Organization.objects.exclude(status=OrganizationStatus.PENDING)
        .filter(reviewed_at__isnull=False)
        .select_related("reviewed_by")
        .order_by("-reviewed_at")[:10]
    )
    return render(request, "organizations/pending_list.html", {"pending": pending, "recent": recent})


@roles_allowed(Role.COORDINATOR)
def review(request, pk):
    """F-08 : fiche d'une inscription et décision."""
    organization = get_object_or_404(Organization, pk=pk)
    form = ReviewForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        approve = form.cleaned_data["decision"] == "approve"
        try:
            review_organization(organization, approve=approve, actor=request.user, reason=form.cleaned_data["reason"])
        except AlreadyReviewed as error:
            messages.error(request, str(error))
        else:
            verb = "validée" if approve else "refusée"
            messages.success(request, f"Inscription de {organization.name} {verb}.")
        return redirect("organizations:pending_list")
    members = organization.members.all()
    return render(
        request, "organizations/review.html", {"organization": organization, "members": members, "form": form}
    )


@roles_allowed(Role.COORDINATOR)
def donor_identity(request, pk):
    """F-10 : compléter les mentions d'un commerce, puis revenir à l'attestation en préparation."""
    organization = get_object_or_404(Organization, pk=pk, type=OrganizationType.MERCHANT)
    form = DonorIdentityForm(request.POST or None, instance=organization)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Fiche de {organization.name} mise à jour.")
        back = request.GET.get("next", "")
        if url_has_allowed_host_and_scheme(back, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
            return redirect(back)
        return redirect("organizations:review", pk=pk)
    return render(request, "organizations/donor_identity.html", {"form": form, "organization": organization})
