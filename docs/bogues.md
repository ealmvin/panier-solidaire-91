# Journal des bogues

Chaque bogue reçoit d'abord un test qui le reproduit, puis le correctif (QR-12).

| ID | Date | Fonctionnalité | Symptôme | Cause | Commit du test | Commit du correctif |
|---|---|---|---|---|---|---|
| B-01 | 19/12/2026 | F-12 | Le bouton « Se déconnecter » renvoie « Accès refusé » (403) pour tous les profils. | La vue `LogoutView` de Django ne déclare aucun profil : le middleware de refus par défaut (QR-05) la bloque. Détecté par le test d'accès généré pour chaque route. | 0754adf | a94f2a9 |
| B-02 | 19/12/2026 | F-12 | Une gérante qui saisit son e-mail avec une majuscule (correction automatique du smartphone) ne peut pas se connecter. | L'e-mail est enregistré en minuscules à l'inscription, mais la connexion compare la saisie à l'identique. Correction : recherche insensible à la casse (`email__iexact`). | d3e638a | a0dd8b2 |
