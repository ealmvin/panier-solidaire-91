from django.shortcuts import render


class RoleAccessMiddleware:
    """Refuse par défaut toute vue qui ne déclare pas ses profils autorisés (QR-05)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        match = request.resolver_match
        if match is not None and match.app_name == "admin":
            return None  # l'administration Django applique déjà is_staff
        if getattr(view_func, "login_required", True) is False:
            return None  # vue publique explicitement marquée login_not_required
        user = request.user
        if not user.is_authenticated:
            return None  # LoginRequiredMiddleware a déjà redirigé vers la connexion
        allowed = getattr(view_func, "allowed_roles", None)
        if not allowed or user.role not in allowed:
            return render(request, "403.html", status=403)
        if getattr(view_func, "requires_approved_organization", False):
            organization = user.organization
            if organization is None or not organization.is_approved:
                return render(
                    request, "accounts/organization_not_approved.html", {"organization": organization}, status=403
                )
        return None
