from django.db import transaction
from django.utils import timezone

from accounts.models import Role, User
from notifications.services import notifier

from .models import ColdTransport, Organization, OrganizationStatus, OrganizationType

ROLE_BY_TYPE = {OrganizationType.MERCHANT: Role.MERCHANT, OrganizationType.CHARITY: Role.CHARITY}


@transaction.atomic
def register_organization(organization: Organization, *, email, password, first_name, last_name, phone) -> User:
    """F-13 : crée la structure PENDING et son premier utilisateur, puis prévient la coordination."""
    organization.status = OrganizationStatus.PENDING
    if organization.type != OrganizationType.CHARITY:
        organization.cold_transport = ColdTransport.NONE
    if organization.type != OrganizationType.MERCHANT:
        organization.legal_form = ""
    organization.save()
    user = User.objects.create_user(
        email=email,
        password=password,
        first_name=first_name,
        last_name=last_name,
        phone=phone,
        role=ROLE_BY_TYPE[organization.type],
        organization=organization,
    )
    coordinators = User.objects.filter(role=Role.COORDINATOR, is_active=True).values_list("email", flat=True)
    transaction.on_commit(
        lambda: notifier.send(
            list(coordinators),
            f"Nouvelle inscription : {organization.name}",
            "notifications/email/registration_pending.txt",
            {"organization": organization, "user": user},
        )
    )
    return user


class AlreadyReviewed(Exception):
    pass


@transaction.atomic
def review_organization(organization: Organization, *, approve: bool, actor: User, reason: str = "") -> Organization:
    """F-08 : valide ou refuse une inscription PENDING ; la décision est tracée (qui, quand)."""
    locked = Organization.objects.select_for_update().get(pk=organization.pk)
    if locked.status != OrganizationStatus.PENDING:
        raise AlreadyReviewed(f"L'inscription de {locked.name} a déjà été traitée.")
    locked.status = OrganizationStatus.APPROVED if approve else OrganizationStatus.REJECTED
    locked.reviewed_at = timezone.now()
    locked.reviewed_by = actor
    locked.rejection_reason = "" if approve else reason
    locked.save(update_fields=["status", "reviewed_at", "reviewed_by", "rejection_reason"])
    members = list(locked.members.filter(is_active=True).values_list("email", flat=True))
    transaction.on_commit(
        lambda: notifier.send(
            members,
            "Votre inscription est validée" if approve else "Votre inscription n'a pas été retenue",
            "notifications/email/registration_reviewed.txt",
            {"organization": locked},
        )
    )
    return locked
