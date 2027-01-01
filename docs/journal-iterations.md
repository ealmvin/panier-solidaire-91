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

## Itération 2 – Une association réserve un lot et confirme sa collecte

- **Dates** : 28 au 31 décembre 2026 (développement le 28 décembre).
- **Objectif** : une association réserve un lot compatible et confirme sa collecte ; le commerce et la coordination suivent le lot.
- **Périmètre prévu** (partie 4) : US-04 (F-02, déjà livrée en itération 1), US-05 (F-04), US-06 (F-05), US-07 (F-06), US-08 (F-09).

### Réalisé

| Élément | État | Preuve |
|---|---|---|
| US-04 / F-02 Suivi des lots | Complété : date de collecte et poids réel visibles par le commerce | `test_f06_merchant_sees_collection` |
| US-05 / F-04 Lots disponibles | Codé et testé | `lots/tests/test_f04_available_lots.py` |
| US-06 / F-05 Réservation | Codé et testé | `lots/tests/test_f05_reservation.py` |
| US-07 / F-06 Collecte | Codé et testé | `lots/tests/test_f06_collect.py` |
| US-08 / F-09 Suivi du réseau | Codé et testé | `lots/tests/test_f09_network_lots.py` |

### Tests et validations

- 129 tests automatisés verts sur PostgreSQL 16, Ruff sans avertissement. La couverture des services de `lots` est de 100 %.
- `test_f05_reserve_lot_twice` lance deux réservations simultanées sur deux connexions PostgreSQL : une seule réussit, l'autre reçoit « Lot déjà réservé par une autre association. »
- Parcours rejoué dans Chromium (profil Pixel 5) sur un serveur local : déclaration de deux lots, lot réfrigéré invisible sans véhicule frigorifique, réservation, refus de la seconde association, collecte avec poids corrigé, suivi par le commerce et la coordination.
- axe-core : aucune violation détectée automatiquement sur les écrans du parcours. L'audit manuel (clavier, lecteur d'écran) reste prévu en itération 3 (T-03).

### Écarts

- **F-09 avec des écrans dédiés**, et non l'administration Django prévue en partie 4 : même choix que pour F-08, et les filtres par association et par période y sont plus simples à utiliser.
- **Verrou de la réservation** : `SELECT … FOR UPDATE` puis mise à jour dans la même transaction, au lieu de l'`UPDATE` conditionnel décrit en partie 3 (§3.5). La garantie est la même, et la vérification du véhicule se fait sous le verrou.
- **E-mail au commerce lors d'une réservation** non envoyé : il relève de F-14, reportée à l'étape 2. Le commerce voit la réservation dans « Mes lots ».
- **Lots en retard** : sans la tâche planifiée T-02 (reportée), un lot dont le créneau est passé garde son statut. Il est masqué aux associations, refusé à la réservation et signalé « créneau terminé » à la coordination.
- **Restent ouverts parmi les critères de fin** : démonstration en recette (pas d'hébergeur), essai sur un vrai smartphone Android 8, modèle d'attestation et format de numéro (H-2).
- **H-4** (lots froids réservés aux véhicules frigorifiques) est appliquée comme hypothèse ; sa validation par la référente reste à consigner.

### Décisions

- htmx reste écarté : réserver et collecter fonctionnent avec de simples formulaires, sans JavaScript.
- Un double appui sur « Réserver » par la même association renvoie sa réservation existante, sans message d'erreur.
- Le poids réel accepte la virgule et le point ; il est prérempli avec l'estimation, donc deux actions suffisent.
- La période de F-09 porte sur le jour de début du retrait.
- La collecte peut être confirmée avant le début du créneau, car la partie 3 n'exige que d'être l'association titulaire. À confirmer avec la référente.

### Bogues

B-03 et B-04 (voir `docs/bogues.md`).

### Complément du 28 décembre – inscription des associations

- **F-13, F-04, F-05 : transport du froid.** La case « véhicule frigorifique » devient une question à trois réponses, car une association peut avoir un sac ou une glacière isotherme sans avoir de véhicule frigorifique (« un petit utilitaire sans frigo », dit l'épicerie du Champtier). Aucun équipement : lots à température ambiante. Sac ou glacière isotherme avec plaques de froid : ambiante et réfrigérés. Véhicule frigorifique : tous les lots.
- **F-13, F-08 : numéro RNA ou SIRET** demandé à l'inscription (SIRET pour un commerce, RNA ou SIRET pour une association) et affiché à la coordination. Seul le format est contrôlé : la coordination vérifie l'existence de la structure.
- **Migration** : les structures qui avaient un véhicule frigorifique le gardent, les autres passent à « Aucun équipement ». Leur numéro reste vide et s'affiche « Non renseigné ». Vérifié sur SQLite et PostgreSQL.
- **Tests** : 147 tests automatisés verts sur PostgreSQL, couverture 94 %. Inscription d'une association et liste des lots rejouées dans Chromium (profil Pixel 5).
- **H-4 reste à valider par la référente.** Sources : le [rappel réglementaire de la DRAAF Occitanie](https://draaf.occitanie.agriculture.gouv.fr/IMG/pdf/rappel_reglementaire_associations_caritatives_dons_vf4_occitanie_impression_cle0714c1.pdf) cite, sans camion frigorifique, les caissons isothermes avec plaques eutectiques ou poches de glace. Le [guide d'hygiène des Restos du Cœur](https://ad93.restosducoeur.org/wp-content/uploads/sites/65/2024/06/b.a.ba_de_lhygiene_aux_rdc_-_juin_2023.pdf) (fiche 2) l'admet aussi pour les surgelés, à −18 °C et dans la limite de 80 km. Réserver les surgelés aux véhicules frigorifiques est donc un choix de prudence du projet, pas une obligation trouvée dans ces sources.

## Itération 3 – La coordination produit l'attestation de don

- **Dates** : 4 au 8 janvier 2027. L'attestation (US-09) est commencée en avance, le 30 décembre 2026, et T-03 et T-04 le 1er janvier 2027.
- **Périmètre prévu** (partie 4) : US-09 (F-10), US-10 (F-13, déjà livrée en itération 1), T-03, T-04.

### Réalisé

| Élément | État | Preuve |
|---|---|---|
| US-09 / F-10 Attestation | Codé et testé | `certificates/tests/`, `lots/tests/test_f10_confirm_value.py`, `organizations/tests/test_f10_donor_identity.py` |
| US-10 / F-13 Inscription | Livré en itération 1, revérifié | `organizations/tests/test_f13_registration.py` |
| T-03 Accessibilité et performance | Contrôlé et corrigé | `docs/accessibilite.md`, `accounts/tests/test_accessibility.py` |
| T-04 Livraison | README et données de démonstration faits ; étiquette `remise` à poser le 8 janvier | `README.md`, `accounts/tests/test_seed_demo.py` |

### Tests et validations

- L'exemple du modèle validé le 30 décembre (3 lots, 422 kg, 1 522,00 €) est rejoué par un test, qui relit les mentions dans le PDF produit.
- `test_f10_simultaneous_issues_attest_the_lot_once` lance deux émissions simultanées sur PostgreSQL : une seule reprend le lot.
- 249 tests automatisés verts sur PostgreSQL, Ruff sans avertissement.
- T-03 : aucun défaut axe-core sur les écrans contrôlés, parcours complet au clavier, Lighthouse à 100 en performance et en accessibilité sur un serveur local (`docs/accessibilite.md`).
- Parcours rejoué dans Chromium : fiche du commerce complétée, valeur confirmée sur mobile, émission, téléchargement.

### Écarts

- **PDF archivé dans PostgreSQL**, et non dans un stockage objet (partie 3) : il n'y a pas encore d'hébergeur. Le PDF, son empreinte SHA-256 et le numéro sont enregistrés dans la même transaction.
- **Valeur en cas d'écart de poids** : RG-09 appliquait le prorata d'office. Il est maintenant proposé au commerce, qui le confirme ou le corrige, car lui seul est responsable de la valeur. L'émission attend sa réponse. Hypothèse à valider par la trésorière.
- **Modèle de données**, à reporter en parties 3 et 6 : forme juridique du commerce, valeur confirmée du lot, quantité et unité du lot attesté, annulation et remplacement, compteur annuel `CertificateSequence`.
- **Accessibilité** : le contrôle se fait sans lecteur d'écran ni vrai smartphone. L'audit complet reste prévu à l'étape 2.
- **Exercice comptable** : la plateforme ne connaît pas celui du commerce. Elle limite la période à 12 mois et rappelle la règle à l'écran.
- **Audit des dépendances** : WeasyPrint amène Pillow, touché par CVE-2026-137940, sans version corrigée au 30 décembre. La faille concerne ImageMath, que ni WeasyPrint ni le projet n'utilisent : elle est ignorée nommément dans l'intégration continue, à retirer dès qu'un correctif paraît.

### Décisions

- Signataire : Bernard Huet, président (validé le 30 décembre 2026). Le PDF laisse un espace pour une signature à la main.
- Numéro `PS91-<année d'émission>-<5 chiffres>`, sans trou (H-2, à valider par la trésorière).
- Une attestation annulée garde son PDF et son numéro ; la nouvelle porte la mention « Annule et remplace ».
- Les champs sont obligatoires par défaut : une phrase le dit au début du formulaire, et les exceptions sont écrites près du champ.
- Une panne d'e-mail n'annule plus l'action : la demande reste visible dans la file de la coordination (B-08). Le renvoi automatique viendra avec F-14.
- WeasyPrint est chargé seulement à l'émission : sans la bibliothèque Pango, le reste de l'application démarre.

### Bogues

B-05 à B-11, trouvés pendant T-03 et la relecture du code (voir `docs/bogues.md`).
