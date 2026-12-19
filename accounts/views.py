from django.contrib.auth import views as auth_views
from django.shortcuts import redirect, render

from .access import roles_allowed
from .models import Role

HOME_BY_ROLE = {
    Role.CHARITY: "accounts:charity_home",
    Role.COORDINATOR: "organizations:pending_list",
}


class LoginView(auth_views.LoginView):
    template_name = "accounts/login.html"
    redirect_authenticated_user = True


@roles_allowed(Role.MERCHANT, Role.CHARITY, Role.COORDINATOR)
def home(request):
    """Redirige chaque profil vers son écran principal."""
    target = HOME_BY_ROLE.get(request.user.role)
    if target is None:
        return render(request, "accounts/home.html")
    return redirect(target)


@roles_allowed(Role.CHARITY)
def charity_home(request):
    """Espace association : les parcours de réservation arrivent en itération 2."""
    return render(request, "accounts/charity_home.html")
