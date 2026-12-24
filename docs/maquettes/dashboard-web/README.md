# Maquettes du dashboard web

Maquette cliquable du dashboard web (issue #7), en français et en arabe, avec un thème clair et un thème sombre.

**Voir la maquette :** https://claude.ai/artifact/SxGFnHGbm9hTAm1mxFLLvk

## Écrans

| Écran | Ce qu'on peut faire | Routes du contrat |
| --- | --- | --- |
| Incidents | Filtrer par type et par statut, ouvrir la fiche d'un incident (compteurs, fin estimée, historique) | 23, 24, 25, 43 |
| Actions des agents | Dans la fiche : prendre en charge, marquer comme résolu, avec une note | 27 |
| Carte | Incidents actifs sur la carte, taille du point selon la gravité | 19 |
| Modération | Signalements à examiner, auteurs suspects (fiabilité sous 0,50), rejet avec motif, blocage d'un compte, rejet d'un incident | 27, 33, 34, 35 |
| Statistiques | Chiffres par type, coupures par heure, heures de coupure par quartier | 39, 40, 41 |

## Design

Couleurs, police, tailles et arrondis : `design/tokens.json`. L'eau et l'électricité ont toujours une icône et le mot. En arabe, tout l'écran passe de droite à gauche.

## Fichier

`dashboard.dc.html` est la source de la maquette. Il ne s'ouvre pas seul dans un navigateur : utilisez le lien ci-dessus.

Les données sont fictives et suivent la forme de `docs/api-contract.md`.
