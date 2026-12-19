# Journal des itérations

Rubriques reprises en partie 5 du dossier : dates, objectif, réalisé, écarts, tests et validations, décisions.

## Itération 1 – Un commerce inscrit et validé déclare un lot

- **Dates** : démarrage le 19 décembre 2026.
- **Objectif** : un commerce inscrit et validé déclare un lot et suit son statut.
- **Périmètre prévu** : T-01, US-01 (F-13), US-02 (F-08), US-03 (F-12), US-04 (F-01), US-05 (F-02).

### Réalisé

| Élément | État | Preuve |
|---|---|---|
| T-01 Socle | Terminé, sauf déploiement en recette | Projet Django 5.2 LTS, 5 modules, modèle de données de la P3 (7 tables), `lots.services.transition` avec `LotEvent`, IC GitHub Actions |
| US-01 / F-13 Inscription | Terminé | `organizations/tests/test_f13_registration.py` |
| US-02 / F-08 Validation | Terminé | `organizations/tests/test_f08_review.py` |
| US-03 / F-12 Accès par profil | Terminé | `accounts/tests/test_f12_access.py` (tests d'accès refusé générés pour chaque route et chaque profil) |
| US-04 / F-01 Déclaration | Terminé | `lots/tests/test_f01_declaration.py` |
| US-05 / F-02 Suivi des lots | Terminé | `lots/tests/test_f02_merchant_lots.py` |

### Tests et validations

- 79 tests automatisés verts, couverture 97 % (seuil QR-04 : 80 %), Ruff sans avertissement.
- Scénario de fin d'itération rejoué sur un serveur local : inscription d'un traiteur, connexion refusée tant que l'inscription est en attente, validation par la coordination, déclaration d'un lot en 3 validations, lot affiché « Disponible », écran suivant prérempli.
- Critères de fin de la P4 : créneau après DLC refusé (`test_f01_pickup_ending_after_use_by_date_is_refused`) ; structure PENDING sans déclaration (`test_f01_pending_organization_cannot_declare`) ; chaque transition crée un `LotEvent`, une transition hors table lève `InvalidTransition` (`lots/tests/test_transition.py`).

### Écarts

- **Calendrier** : la remise du dossier est fixée au 11 janvier 2027, avant la fin prévue de l'itération 3 (29 janvier). Les itérations sont resserrées.
- **Déploiement en recette** non fait : il faut un compte chez l'hébergeur (Clever Cloud ou Scalingo). Le `Procfile` est prêt.
- **Notifications synchrones** : les e-mails partent pendant la requête, après validation de la transaction (`on_commit`). La file de tâches PostgreSQL prévue en P3 arrive avec F-14.
- **htmx non intégré** : aucun écran de l'itération 1 n'en a besoin, et le fichier minifié (52 Ko) dépasse à lui seul le budget de 50 Ko de JavaScript de QR-10. À réévaluer en itération 2 pour la réservation.
- **Modèle de données** : ajout de `Lot.unit` (pièces, sacs, cagettes, portions, palettes), absent de la P3, pour exprimer « 4 cagettes » ou « 40 portions » du document C. À reporter dans le tableau de correspondance de la P6.
- **Écran d'attente** : un commerce en attente peut se connecter ; il voit une page qui explique que son inscription doit être validée.

### Décisions

- Contrôle d'accès « refusé par défaut » : `LoginRequiredMiddleware` de Django 5.1+ et `RoleAccessMiddleware` ; chaque vue déclare ses profils avec `roles_allowed`. Un test vérifie qu'aucune route n'échappe à la règle.
- La déclaration en 3 écrans garde le brouillon en session : elle fonctionne sans JavaScript (amélioration progressive, RGAA).
- Préremplissage depuis le dernier lot : dates recalées sur aujourd'hui (même durée de conservation, même heure de retrait, lendemain si le créneau est passé).
- `config/settings_test.py` : pytest-django charge les réglages avant `conftest.py`, il faut donc un module de réglages dédié aux tests.

### Bogues

B-01 et B-02 (voir `docs/bogues.md`).
