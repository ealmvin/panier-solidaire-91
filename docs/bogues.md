# Journal des bogues

Chaque bogue reçoit d'abord un test qui le reproduit, puis le correctif (QR-12).

| ID | Date | Fonctionnalité | Symptôme | Cause | Commit du test | Commit du correctif |
|---|---|---|---|---|---|---|
| B-01 | 19/12/2026 | F-12 | Le bouton « Se déconnecter » renvoie « Accès refusé » (403) pour tous les profils. | La vue `LogoutView` de Django ne déclare aucun profil : le middleware de refus par défaut (QR-05) la bloque. Détecté par le test d'accès généré pour chaque route. | 0754adf | a94f2a9 |
| B-02 | 19/12/2026 | F-12 | Une gérante qui saisit son e-mail avec une majuscule (correction automatique du smartphone) ne peut pas se connecter. | L'e-mail est enregistré en minuscules à l'inscription, mais la connexion compare la saisie à l'identique. Correction : recherche insensible à la casse (`email__iexact`). | d3e638a | a0dd8b2 |
| B-03 | 28/12/2026 | F-01 | Le récapitulatif de la déclaration affiche « réfrigérée (0 à 4 °c) » : l'unité est fausse. | Le filtre `lower` du gabarit met tout le libellé en minuscules, unité comprise. Trouvé à la relecture du code. Correction : seule l'initiale passe en minuscule. | a952e45 | 0dda983 |
| B-04 | 28/12/2026 | F-08, F-09 | La légende des tableaux de la coordination s'affiche à l'intérieur de la première colonne, sous les en-têtes. | La classe `.helptext` impose `display: block` à la balise `caption`, qui perd son rôle dans le tableau. Trouvé sur les captures d'écran du parcours rejoué. Correction : style dédié à `caption`. | 8b335c7 | b705284 |
| B-05 | 01/01/2027 | F-13 | Sur smartphone, le champ « Téléphone » de l'inscription ouvre le clavier alphabétique. | L'attribut `type` est écrit deux fois (`text` puis `tel`), car `tel` était ajouté par `attrs`. Le navigateur ne garde que le premier. Trouvé par le contrôle du HTML des écrans (T-03). Correction : `input_type` du widget. | 4a27710 | 89ac1c5 |
| B-06 | 01/01/2027 | F-01 | Le récapitulatif de la déclaration affiche « 2.5 kg · 1245.50 € », avec un point. | Le texte est construit en Python avec une chaîne formatée, qui ignore la langue française. Trouvé en rejouant la déclaration (T-03). Correction : `number_format` de Django. | 39a0e43 | 1393e47 |
| B-07 | 01/01/2027 | F-01 | L'adresse `/commerce/lots/nouveau/0/` provoque une erreur 500. | L'adresse accepte tout nombre entier, et l'étape 0 n'existe pas dans la table des écrans (`KeyError`). Trouvé à la relecture du code. Correction : réponse 404 pour une étape inconnue. | 69a6936 | 53f51a5 |
| B-08 | 01/01/2027 | F-13, F-08 | Si le serveur d'e-mail est en panne, le visiteur voit une erreur 500 alors que son inscription est enregistrée. S'il recommence, son e-mail est refusé comme déjà utilisé. | L'e-mail part pendant la requête, après l'enregistrement, et son échec n'est pas géré. Trouvé à la relecture du code. Correction : l'échec est noté dans le journal du serveur, sans donnée personnelle, et l'attente est limitée à 10 secondes. | 61a1a69 | 55ba77c |
| B-09 | 01/01/2027 | F-08 | À 320 px de large, la fiche d'une inscription et le tableau des dernières décisions débordent de l'écran. | Une adresse e-mail longue ne passe pas à la ligne, et le tableau n'a pas de zone de défilement. Trouvé en mesurant la largeur des écrans (T-03, RGAA 10.11). Correction : retour à la ligne et zone de défilement. | 6143fb0 | 66e579b |
| B-10 | 01/01/2027 | Tous les écrans | Au clavier, le contour jaune du lien ou du bouton actif se voit mal sur fond clair. | Contraste de 2:1, il en faut 3:1 (RGAA 10.7). axe-core ne contrôle pas ce point. Trouvé en calculant le contraste (T-03). Correction : contour noir, blanc dans l'en-tête vert. | 5a99b38 | 28f2dd1 |
| B-11 | 01/01/2027 | F-12 | À la connexion, les erreurs ne sont pas reliées aux champs pour un lecteur d'écran, et le message dit à tort que l'e-mail est sensible à la casse. | Le gabarit écrit les champs à la main, sans `aria-describedby`, et le message par défaut de Django est faux depuis B-02. Trouvé au contrôle des écrans en erreur (T-03, RGAA 11.10). Correction : attributs ajoutés et message propre au projet. | 7895d9b | e8f8185 |

## Reproduire et vérifier

Conditions de reproduction sur la version qui précède le correctif (`git checkout <commit du test>`), et test qui valide
le correctif. Les comptes sont ceux du README.

| ID | Conditions de reproduction | Test de validation |
|---|---|---|
| B-01 | Se connecter avec n'importe quel compte, puis choisir « Se déconnecter ». | `test_f12_every_route_declares_access` |
| B-02 | Se connecter avec `Boulangerie@demo.panier91.fr`, avec une majuscule. | `test_f12_login_email_is_case_insensitive` |
| B-03 | Commerce : déclarer un lot « Réfrigérée », aller à l'écran 3. | `test_f01_summary_keeps_celsius_unit` |
| B-04 | Coordination : ouvrir « Lots du réseau » avec au moins un lot. | `test_f08_table_caption_stays_outside_columns` |
| B-05 | Visiteur : ouvrir `/inscription/` sur un smartphone et toucher « Téléphone ». | `test_f13_phone_opens_the_numeric_keypad` |
| B-06 | Commerce : déclarer un lot de 2,5 kg, aller à l'écran 3. | `test_f01_summary_uses_decimal_comma` |
| B-07 | Commerce : ouvrir `/commerce/lots/nouveau/0/`. | `test_f01_unknown_step_is_not_found` |
| B-08 | Configurer un serveur SMTP injoignable, puis envoyer une inscription. | `test_f13_registration_survives_mail_failure` |
| B-09 | Coordination : ouvrir la fiche du Primeur Bio d'Essonne dans une fenêtre de 320 px. | `test_t03_narrow_screen_keeps_content_inside` |
| B-10 | Parcourir un écran avec la touche Tabulation. | `test_t03_focus_ring_is_visible` |
| B-11 | Envoyer le formulaire de connexion vide, puis avec un mauvais mot de passe. | `test_t03_login_errors_are_linked_and_true` |
