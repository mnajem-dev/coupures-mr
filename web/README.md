# Dashboard web — Abdellahi

Interface des agents, modérateurs et admins, en React.

## Démarrer

Il faut Node.js 22.12 ou plus récent.

```bash
cd web
npm ci
cp .env.example .env    # adresse de l'API ; sans ce fichier, les données affichées sont fausses
npm run dev      # http://localhost:5173
npm run build    # vérifie les types puis construit dist/
npm run lint
npm test         # règles des actions par rôle
```

Dans l'invite de commandes Windows (cmd), remplacez `cp` par `copy`.

## Ce que contient `web/`

Vite, React, TypeScript et `react-router-dom` pour la navigation. Les couleurs et les polices viennent de `../design/tokens.css`.

| Fichier | Rôle |
| --- | --- |
| `src/App.tsx` | routes et session : sans compte connecté, on arrive sur la connexion |
| `src/api.ts` | client du contrat d'API : jetons, rafraîchissement, erreurs, fausses données |
| `src/pages/Login.tsx` | connexion |
| `src/pages/Incidents.tsx` | liste des incidents, avec filtres (statut, type, quartier) et pages |
| `src/pages/IncidentDetail.tsx` | fiche d'un incident, en lecture seule |
| `src/ui.tsx`, `src/app.css` | composants communs et styles |
| `src/i18n.ts` | textes en français |

La carte, les actions des agents, les coupures programmées, la modération, l'administration et les statistiques ne sont pas encore codées. Ajoutez une bibliothèque quand un écran en a besoin, et commitez `package-lock.json` avec. Par exemple, pour la carte et les graphiques :

```bash
npm install leaflet react-leaflet recharts
```

## Écrans prévus

| Écran | Rôles | Routes du contrat |
| --- | --- | --- |
| Connexion | tous | 2, 3, 4 |
| Liste des incidents, avec filtres | agent, modérateur, admin | 23, 24, 25 |
| Carte des incidents | agent, modérateur, admin | 19 |
| Prendre en charge, résoudre | agent | 27 |
| Coupures programmées | agent | 28 à 32 |
| Modération | modérateur | 33, 34, 35 |
| Utilisateurs et quartiers | admin | 12, 13, 17, 18 |
| Statistiques et export | tous | 39 à 42 |

## Choisir l'adresse de l'API

`VITE_API_URL`, dans `web/.env`, donne l'adresse de l'API. La valeur de `.env.example`, `http://localhost:8000/api/v1`, convient au backend lancé avec Docker sur le même PC.

- Vite lit `.env` au démarrage : relancez `npm run dev` (ou `npm run build`) après chaque changement.
- Le serveur Vite tourne sur `http://localhost:5173`, déjà autorisé dans `CORS_ALLOWED_ORIGINS`.
- Pour vérifier : après `seed_demo`, connectez-vous avec un [compte de démo](../README.md#comptes-de-démo). La liste doit montrer beaucoup plus que les deux incidents des fausses données (n° 88 et 91).

## Travailler sans le backend

Sans `VITE_API_URL` (ligne commentée ou pas de fichier `.env`), le dashboard répond avec les fausses données de `../docs/mocks/`, et tout mot de passe est accepté.
