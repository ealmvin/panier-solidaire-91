"""Contrôle d'accès par profil (F-12, QR-05).

Toute vue est refusée par défaut : `RoleAccessMiddleware` renvoie 403 pour une vue
qui ne déclare pas explicitement les profils autorisés avec `roles_allowed`.
Les vues publiques utilisent `django.contrib.auth.decorators.login_not_required`.
"""

from collections.abc import Callable


def roles_allowed(*roles: str, approved_organization: bool = False) -> Callable:
    """Déclare les profils autorisés sur une vue.

    approved_organization : la structure de l'utilisateur doit être APPROVED
    (une structure PENDING ne peut ni déclarer ni réserver, F-08).
    """
    if not roles:
        raise ValueError("roles_allowed exige au moins un profil.")

    def decorator(view_func):
        view_func.allowed_roles = frozenset(roles)
        view_func.requires_approved_organization = approved_organization
        return view_func

    return decorator
