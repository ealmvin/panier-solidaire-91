from django.contrib.auth import views as auth_views
from django.shortcuts import redirect, render

from .access import roles_allowed
from .models import Role

HOME_BY_ROLE = {
    Role.MERCHANT: "lots:merchant_lot_list",
    Role.CHARITY: "accounts:charity_home",
    Role.COORDINATOR: "organizations:pending_list",
}


class LoginView(auth_views.LoginView):
    template_name = "accounts/login.html"
    redirect_authenticated_user = True


ALL_ROLES = (Role.MERCHANT, Role.CHARITY, Role.COORDINATOR)

# B-01 : la vue de déconnexion de Django ne déclare aucun profil, le refus par défaut la bloquait (403).
logout_view = roles_allowed(*ALL_ROLES)(auth_views.LogoutView.as_view())


@roles_allowed(*ALL_ROLES)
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
