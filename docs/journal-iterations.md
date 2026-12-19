# Journal des itérations

Rubriques reprises en partie 5 du dossier : dates, objectif, réalisé, écarts, tests et validations, décisions.

## Itération 1 – Un commerce inscrit et validé déclare un lot

- **Dates** : démarrage le 19 décembre 2026.
- **Objectif** : un commerce inscrit et validé déclare un lot et suit son statut.
- **Périmètre prévu** : T-01, US-01 (F-13), US-02 (F-08), US-03 (F-12), US-04 (F-01), US-05 (F-02).

### Notes au fil de l'eau

- 19/12 : date de remise du dossier fixée au 11 janvier 2027, plus tôt que le planning de la P4 (fin d'itération 3 le 29 janvier). Décision : resserrer le périmètre sur les Must.
- 19/12 : T-01 – le contrôle d'accès est « refusé par défaut » via un middleware (`RoleAccessMiddleware`) combiné au `LoginRequiredMiddleware` de Django 5.1+ ; une vue sans profil déclaré renvoie 403 (QR-05).
- 19/12 : T-01 – pytest-django charge les réglages avant `conftest.py` : un module `config/settings_test.py` fournit la configuration des tests.
