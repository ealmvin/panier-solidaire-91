# Journal des bogues

Chaque bogue reçoit d'abord un test qui le reproduit, puis le correctif (QR-12).

| ID | Date | Fonctionnalité | Symptôme | Cause | Commit du test | Commit du correctif |
|---|---|---|---|---|---|---|
| B-01 | 19/12/2026 | F-12 | Le bouton « Se déconnecter » renvoie « Accès refusé » (403) pour tous les profils. | La vue `LogoutView` de Django ne déclare aucun profil : le middleware de refus par défaut (QR-05) la bloque. Détecté par le test d'accès généré pour chaque route. | 0754adf | a94f2a9 |
| B-02 | 19/12/2026 | F-12 | Une gérante qui saisit son e-mail avec une majuscule (correction automatique du smartphone) ne peut pas se connecter. | L'e-mail est enregistré en minuscules à l'inscription, mais la connexion compare la saisie à l'identique. Correction : recherche insensible à la casse (`email__iexact`). | d3e638a | a0dd8b2 |
| B-03 | 28/12/2026 | F-01 | Le récapitulatif de la déclaration affiche « réfrigérée (0 à 4 °c) » : l'unité est fausse. | Le filtre `lower` du gabarit met tout le libellé en minuscules, unité comprise. Trouvé à la relecture du code. Correction : seule l'initiale passe en minuscule. | a952e45 | 0dda983 |
| B-04 | 28/12/2026 | F-08, F-09 | La légende des tableaux de la coordination s'affiche à l'intérieur de la première colonne, sous les en-têtes. | La classe `.helptext` impose `display: block` à la balise `caption`, qui perd son rôle dans le tableau. Trouvé sur les captures d'écran du parcours rejoué. Correction : style dédié à `caption`. | 8b335c7 | b705284 |
