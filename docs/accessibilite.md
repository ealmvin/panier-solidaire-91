# Contrôle d'accessibilité et de performance (T-03)

Contrôle du 1er janvier 2027, d'après les critères du [RGAA 4.1.2](https://accessibilite.numerique.gouv.fr/).
C'est un contrôle ciblé, et non un audit complet des 106 critères : l'audit complet est prévu à l'étape 2 (partie 4).

## Méthode

- **Écrans** : les quatre écrans prévus (F-01, F-04, F-05, F-06), plus connexion, inscription, suivi et attestations,
  y compris avec des erreurs de saisie.
- **axe-core**, règles WCAG A et AA et bonnes pratiques, dans Chromium.
- **Clavier** : chaque écran parcouru avec Tabulation par un script. Tous les éléments actifs sont atteints, et le
  contour est visible.
- **Largeur de 320 px** : aucun écran ne défile horizontalement, sauf les grands tableaux dans leur propre zone.
- **Lighthouse** en profil mobile (réseau et processeur ralentis), sur un serveur local hors mode DEBUG.

## Résultats

| Écran | axe-core | Lighthouse performance | Lighthouse accessibilité | Page transférée |
|---|---|---|---|---|
| Connexion | 0 défaut | 100 | 100 | 5,7 Ko |
| F-01 Déclaration, écran 1 | 0 défaut | 100 | 100 | 8,0 Ko |
| F-04 Lots disponibles | 0 défaut | 100 | 100 | 6,7 Ko |
| F-05 Mes réservations | 0 défaut | 100 | 100 | 6,0 Ko |
| F-06 Collecte | 0 défaut | 100 | 100 | 6,3 Ko |

QR-10 est respectée : moins de 150 Ko par page, aucun JavaScript, performance d'au moins 90.
Les scores viennent d'un serveur local : ils sont à refaire en recette, avec un vrai réseau.

## Corrections

| Critère RGAA | Constat | Correction |
|---|---|---|
| 10.7 Focus visible | Contour trop pâle sur fond clair | B-10 |
| 10.11 Affichage à 320 px | Deux écrans de la coordination débordaient | B-09 |
| 11.10 Contrôle de saisie | Erreurs de connexion non reliées aux champs | B-11 |
| 11.10 Contrôle de saisie | Champs obligatoires non annoncés | Phrase au début de chaque formulaire |
| 11.13 Saisie automatique | Nom, prénom et adresse non déclarés au navigateur | Attributs `autocomplete` à l'inscription |
| 8.2 Code valide | Attribut `type` écrit deux fois | B-05 |
| 8.6 Titre de page | Une page en erreur gardait le même titre | « Erreur : » au début du titre |
| 6.1 Liens explicites | Deux liens « Modifier » identiques | Texte ajouté pour les lecteurs d'écran |

## Ce qui n'est pas contrôlé

- Lecture avec un vrai lecteur d'écran (VoiceOver, NVDA ou TalkBack).
- Essai sur un vrai smartphone.
- PDF des attestations : ses balises d'accessibilité ne sont pas vérifiées.
- Administration Django, réservée au personnel technique.
- Déclaration d'accessibilité, obligatoire à l'ouverture du service : à écrire après l'audit complet.
