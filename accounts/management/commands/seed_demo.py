"""Comptes et structures de démonstration, tirés du document C du sujet.

Usage : python manage.py seed_demo [--password MOT_DE_PASSE] [--lots]
--lots ajoute quatre lots du tableur, un par situation : disponible, disponible et réfrigéré, réservé, collecté.
Ne jamais lancer en production : la commande refuse si DEBUG est faux, sauf --force.
"""

from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import Role, User
from lots.models import ExpiryType, FoodCategory, Lot, QuantityUnit, StorageType
from lots.services import collect_reservation, declare_lot, reserve_lot
from organizations.models import ColdTransport, Organization, OrganizationStatus, OrganizationType

DEMO = [
    # (structure, type, statut, commune, code postal, transport du froid, e-mail, prénom, nom)
    (
        "Boulangerie Ferrier",
        "MERCHANT",
        "APPROVED",
        "Corbeil-Essonnes",
        "91100",
        "NONE",
        "boulangerie@demo.panier91.fr",
        "Claire",
        "Ferrier",
    ),
    (
        "Supermarché Les Arcades",
        "MERCHANT",
        "APPROVED",
        "Évry-Courcouronnes",
        "91000",
        "NONE",
        "supermarche@demo.panier91.fr",
        "Marc",
        "Delorme",
    ),
    (
        "Primeur Bio d'Essonne",
        "MERCHANT",
        "PENDING",
        "Massy",
        "91300",
        "NONE",
        "primeur@demo.panier91.fr",
        "Inès",
        "Martin",
    ),
    (
        "Accueil Fraternel de Corbeil",
        "CHARITY",
        "APPROVED",
        "Corbeil-Essonnes",
        "91100",
        "NONE",
        "association@demo.panier91.fr",
        "Gilles",
        "Lemoine",
    ),
    (
        "Le Relais Alimentaire de Grigny",
        "CHARITY",
        "APPROVED",
        "Grigny",
        "91350",
        "VEHICLE",
        "relais@demo.panier91.fr",
        "Samia",
        "Haddad",
    ),
    (
        "Épicerie solidaire du Champtier",
        "CHARITY",
        "APPROVED",
        "Évry-Courcouronnes",
        "91000",
        "ISOTHERMAL",
        "epicerie@demo.panier91.fr",
        "Gérard",
        "Lemoine",
    ),
]
COORDINATOR = ("coordination@demo.panier91.fr", "Hélène", "Vasseur")

# Le tableur ne donne ni le poids ni la valeur du pain : 8 kg et 40 € sont des estimations.
DEMO_LOTS = [
    # (commerce, association, collecté, nature, description, quantité, unité, kg, €, conservation, type de date, jours)
    (
        "supermarche",
        "epicerie",
        True,
        "FRUITS_VEGETABLES",
        "Fruits et légumes",
        4,
        "CRATE",
        38,
        95,
        "AMBIENT",
        "BEST_BEFORE",
        3,
    ),
    ("boulangerie", None, False, "BAKERY", "Pain de la veille", 20, "PIECE", 8, 40, "AMBIENT", "BEST_BEFORE", 1),
    ("supermarche", None, False, "DAIRY", "Yaourts", 40, "PIECE", 22, 61, "CHILLED", "USE_BY", 1),
    ("boulangerie", "association", False, "BAKERY", "Viennoiseries", 60, "PIECE", 6, 45, "AMBIENT", "BEST_BEFORE", 1),
]


def _user(name):
    return User.objects.get(email=f"{name}@demo.panier91.fr")


def create_demo_lots() -> int:
    """Passe par les services métier, pour que l'historique des lots soit complet."""
    if Lot.objects.filter(merchant__members__email__endswith="@demo.panier91.fr").exists():
        return 0
    now = timezone.now().replace(second=0, microsecond=0)
    for merchant, charity, collected, category, what, quantity, unit, kg, euros, storage, expiry, days in DEMO_LOTS:
        lot = declare_lot(
            _user(merchant),
            category=FoodCategory(category),
            description=what,
            quantity=quantity,
            unit=QuantityUnit(unit),
            weight_kg=Decimal(kg),
            declared_value_cents=euros * 100,
            storage_type=StorageType(storage),
            expiry_type=ExpiryType(expiry),
            expiry_date=timezone.localdate() + timedelta(days=days),
            pickup_start=now + timedelta(hours=1),
            pickup_end=now + timedelta(hours=5),
        )
        if charity:
            reservation = reserve_lot(lot, _user(charity))
            if collected:
                collect_reservation(reservation, reservation.reserved_by, lot.weight_kg)
    return len(DEMO_LOTS)


class Command(BaseCommand):
    help = "Crée les comptes de démonstration (un par profil) décrits dans le README."

    def add_arguments(self, parser):
        parser.add_argument("--password", default="demo-panier-91", help="Mot de passe commun des comptes de démo.")
        parser.add_argument("--force", action="store_true", help="Autorise la commande hors DEBUG (recette).")

        parser.add_argument("--lots", action="store_true", help="Ajoute quatre lots, sauf s'il en existe déjà.")

    @transaction.atomic
    def handle(self, *args, password, force, lots=False, **options):
        if not settings.DEBUG and not force:
            raise CommandError("Données de démonstration refusées hors DEBUG (ajouter --force en recette).")
        email, first, last = COORDINATOR
        if not User.objects.filter(email=email).exists():
            User.objects.create_user(
                email=email, password=password, role=Role.COORDINATOR, first_name=first, last_name=last
            )
        for name, org_type, status, city, postal, cold, email, first, last in DEMO:
            org, _ = Organization.objects.get_or_create(
                name=name,
                defaults=dict(
                    type=OrganizationType(org_type),
                    status=OrganizationStatus(status),
                    address="Adresse de démonstration",
                    postal_code=postal,
                    city=city,
                    phone="01 60 00 00 00",
                    cold_transport=ColdTransport(cold),
                ),
            )
            if not User.objects.filter(email=email).exists():
                User.objects.create_user(
                    email=email,
                    password=password,
                    role=Role(org_type),
                    organization=org,
                    first_name=first,
                    last_name=last,
                )
        self.stdout.write(self.style.SUCCESS(f"Comptes de démonstration prêts (mot de passe : {password})."))
        if lots:
            count = create_demo_lots()
            message = f"{count} lots ajoutés." if count else "Des lots de démonstration existent déjà : rien ajouté."
            self.stdout.write(message)
