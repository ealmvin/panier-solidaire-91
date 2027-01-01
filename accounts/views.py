from django.contrib.auth import views as auth_views
from django.shortcuts import redirect, render

from .access import roles_allowed
from .forms import LoginForm
from .models import Role

HOME_BY_ROLE = {
    Role.MERCHANT: "lots:merchant_lot_list",
    Role.CHARITY: "lots:available_lot_list",
    Role.COORDINATOR: "organizations:pending_list",
}


class LoginView(auth_views.LoginView):
    form_class = LoginForm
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
