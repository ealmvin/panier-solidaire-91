"""Comptes et structures de démonstration, tirés du document C du sujet.

Usage : python manage.py seed_demo [--password MOT_DE_PASSE]
Ne jamais lancer en production : la commande refuse si DEBUG est faux, sauf --force.
"""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import Role, User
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


class Command(BaseCommand):
    help = "Crée les comptes de démonstration (un par profil) décrits dans le README."

    def add_arguments(self, parser):
        parser.add_argument("--password", default="demo-panier-91", help="Mot de passe commun des comptes de démo.")
        parser.add_argument("--force", action="store_true", help="Autorise la commande hors DEBUG (recette).")

    @transaction.atomic
    def handle(self, *args, password, force, **options):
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
