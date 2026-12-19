from django.db import transaction

from accounts.models import Role, User
from notifications.services import notifier

from .models import Organization, OrganizationStatus, OrganizationType

ROLE_BY_TYPE = {OrganizationType.MERCHANT: Role.MERCHANT, OrganizationType.CHARITY: Role.CHARITY}


@transaction.atomic
def register_organization(organization: Organization, *, email, password, first_name, last_name, phone) -> User:
    """F-13 : crée la structure PENDING et son premier utilisateur, puis prévient la coordination."""
    organization.status = OrganizationStatus.PENDING
    if organization.type != OrganizationType.CHARITY:
        organization.has_cold_vehicle = False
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
