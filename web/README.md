# Dashboard web — Abdellahi

Interface des agents, modérateurs et admins, en React.

## Initialiser (une seule fois, dans une PR)

```bash
cd web
npm create vite@latest . -- --template react-ts
npm install react-router-dom leaflet react-leaflet recharts
```

## Écrans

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

## Travailler sans le backend

Utilisez les fichiers de `../docs/mocks/` tant que le backend n'est pas prêt. Le serveur Vite tourne sur `http://localhost:5173`, déjà autorisé dans `CORS_ALLOWED_ORIGINS`.
