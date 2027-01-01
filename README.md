# Le Panier Solidaire 91 – MVP

Plateforme de dons alimentaires entre commerces et associations de l'Essonne.
Monolithe modulaire Django 5.2 LTS, rendu côté serveur, PostgreSQL.

- [Essayer en cinq minutes](#essayer-en-cinq-minutes)
- [Comptes de démonstration](#comptes-de-démonstration)
- [Parcours à rejouer](#parcours-à-rejouer)
- [Installation avec PostgreSQL](#installation-avec-postgresql)
- [Tests et qualité](#tests-et-qualité)
- [Modules](#modules) et [documentation](#documentation)

## Essayer en cinq minutes

Il faut seulement Python 3.12 ou plus. Les données sont dans un fichier SQLite, sans PostgreSQL à installer.

```bash
git clone https://github.com/ealmvin/panier-solidaire-91.git
cd panier-solidaire-91
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
export DJANGO_DEBUG=true DATABASE_URL=sqlite:///db.sqlite3
python manage.py migrate
python manage.py seed_demo --lots
python manage.py runserver
```

Ouvrir http://127.0.0.1:8000. Dans un nouveau terminal, refaire les lignes `cd`, `source` et `export` avant `runserver`.

**PDF des attestations.** Il demande la bibliothèque Pango. Sans elle, tout le reste fonctionne, et l'émission d'une
attestation affiche un message d'erreur.

- Mac : `brew install pango`. Si elle reste introuvable : `export DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib`.
- Debian ou Ubuntu : `sudo apt install libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-dejavu-core`.

## Comptes de démonstration

`python manage.py seed_demo` crée les comptes. Avec `--lots`, la commande ajoute aussi quatre lots, tirés du tableur de
l'association. Elle peut être relancée sans créer de doublon, et refuse de tourner hors DEBUG (`--force` en recette).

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

## Parcours à rejouer

1. **Inscription** : sans compte, « Demander l'inscription de votre structure ». Puis, avec la coordination, ouvrir la
   demande et la valider.
2. **Don** : avec la boulangerie, « Déclarer un lot » en trois écrans.
3. **Réservation et collecte** : avec l'Accueil Fraternel, réserver un lot, puis « Mes réservations » et « Confirmer la
   collecte ». Les yaourts, réfrigérés, n'apparaissent pas pour cette association, mais pour les deux autres.
4. **Attestation** : avec la coordination, « Attestations », « Produire une attestation », choisir le Supermarché Les
   Arcades et la date du jour. Compléter la fiche du commerce (un SIRET de 14 chiffres suffit), puis émettre le PDF.

## Installation avec PostgreSQL

PostgreSQL 14 ou plus est la base visée en production. Les deux tests de demandes simultanées ne tournent qu'avec elle.

```bash
createdb panier               # ou utiliser une base existante
cp .env.example .env          # puis adapter DATABASE_URL ; mettre entre guillemets une valeur qui contient des espaces
set -a; source .env; set +a
python manage.py migrate
```

| Variable | Rôle |
|---|---|
| `DATABASE_URL` | Adresse de la base |
| `DJANGO_DEBUG` | `true` en local seulement |
| `DJANGO_SECRET_KEY` | Obligatoire hors DEBUG |
| `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS` | Domaines du site, séparés par des virgules |
| `DJANGO_EMAIL_BACKEND`, `DJANGO_DEFAULT_FROM_EMAIL` | E-mails, affichés dans le terminal par défaut |
| `ASSOCIATION_REGISTRATION_NUMBER`, `ASSOCIATION_ADDRESS` | Mentions de l'attestation, obligatoires hors DEBUG |
| `ASSOCIATION_NAME`, `ASSOCIATION_CITY`, `ASSOCIATION_PURPOSE`, `ASSOCIATION_SIGNATORY` | Autres mentions, avec une valeur par défaut |

En local, le numéro et l'adresse manquants s'impriment « [à compléter] » sur l'attestation.

## Tests et qualité

```bash
pytest --cov                  # tests et couverture
ruff check . && ruff format --check .
pip-audit -r requirements.txt --ignore-vuln CVE-2026-137940   # raison dans .github/workflows/ci.yml
```

Les tests d'attestation ont besoin de Pango. GitHub Actions relance tout à chaque demande de fusion, avec PostgreSQL.

## Modules

| Module | Rôle | Fonctionnalités livrées |
|---|---|---|
| `accounts` | Utilisateurs, profils, contrôle d'accès | F-12 |
| `organizations` | Commerces et associations, inscriptions | F-08, F-13 |
| `lots` | Lots, réservations, historique | F-01, F-02, F-04, F-05, F-06, F-09 |
| `certificates` | Attestations de don | F-10 |
| `notifications` | Envoi des e-mails d'inscription | F-08, F-13 |

Reportées à l'étape 2 : F-03, F-07, F-11 et F-14.

## Documentation

- [Journal des itérations](docs/journal-iterations.md)
- [Journal des bogues](docs/bogues.md)
- [Contrôle d'accessibilité et de performance](docs/accessibilite.md)
