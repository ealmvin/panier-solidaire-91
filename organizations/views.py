from django.contrib.auth.decorators import login_not_required
from django.shortcuts import redirect, render

from .forms import RegistrationForm
from .services import register_organization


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
