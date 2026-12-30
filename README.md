# Le Panier Solidaire 91 – MVP

Plateforme de dons alimentaires entre commerces et associations de l'Essonne.
Monolithe modulaire Django 5.2 LTS, rendu côté serveur, PostgreSQL.

## Installation

Prérequis : Python 3.12 ou plus, PostgreSQL 14 ou plus, et Pango pour le PDF des attestations
(`brew install pango` sur Mac, `apt install libpango-1.0-0 libpangoft2-1.0-0 fonts-dejavu-core` sur Debian ou Ubuntu).
Sans Pango, l'application fonctionne, mais l'émission d'une attestation affiche un message d'erreur.
Sur Mac, si Pango est installé mais introuvable : `export DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib`.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env          # puis adapter les valeurs
createdb panier               # ou utiliser DATABASE_URL vers une base existante
export $(grep -v '^#' .env | xargs)
python manage.py migrate
```

## Comptes de démonstration

```bash
python manage.py seed_demo          # refuse hors DEBUG ; --force en recette
```

Mot de passe commun : `demo-panier-91` (modifiable avec `--password`).

| Profil | E-mail | Structure |
|---|---|---|
| Coordination | coordination@demo.panier91.fr | Hélène Vasseur (pas de structure) |
| Commerce validé | boulangerie@demo.panier91.fr | Boulangerie Ferrier, Corbeil-Essonnes |
| Commerce validé | supermarche@demo.panier91.fr | Supermarché Les Arcades, Évry-Courcouronnes |
| Commerce en attente | primeur@demo.panier91.fr | Primeur Bio d'Essonne, Massy |
| Association | association@demo.panier91.fr | Accueil Fraternel de Corbeil (aucun équipement pour le froid) |
| Association | relais@demo.panier91.fr | Le Relais Alimentaire de Grigny (véhicule frigorifique) |
| Association | epicerie@demo.panier91.fr | Épicerie solidaire du Champtier (sac ou glacière isotherme) |

## Lancement

```bash
python manage.py runserver
```

## Attestations de don

Menu « Attestations » du compte de coordination. Le PDF reprend les mentions de l'association définies par les
variables `ASSOCIATION_REGISTRATION_NUMBER`, `ASSOCIATION_ADDRESS`, `ASSOCIATION_CITY`, `ASSOCIATION_NAME`,
`ASSOCIATION_PURPOSE` et `ASSOCIATION_SIGNATORY`. En local (`DJANGO_DEBUG=true`), le numéro et l'adresse
manquants s'affichent « [à compléter] » ; hors DEBUG, l'émission est refusée.

## Tests et qualité

```bash
pytest --cov                  # tests et couverture
ruff check . && ruff format --check .
pip-audit -r requirements.txt --ignore-vuln CVE-2026-137940   # raison dans .github/workflows/ci.yml
```

## Modules

| Module | Rôle | Fonctionnalités |
|---|---|---|
| `accounts` | Utilisateurs, profils, contrôle d'accès | F-12 |
| `organizations` | Commerces et associations, inscriptions | F-08, F-13 |
| `lots` | Lots, réservations, historique | F-01 à F-07, F-09, F-11 |
| `certificates` | Attestations de don | F-10 |
| `notifications` | E-mails | F-14 |
