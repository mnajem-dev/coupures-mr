# Coupures.mr

Plateforme participative pour signaler, suivre et anticiper les coupures d'eau et d'électricité en Mauritanie.

Projet de module — Supnum, Licence 3 DSI — groupe de 7 membres — **rendu le 18 janvier 2027**.

- **Backend** : Python, Django REST Framework, GeoDjango + PostGIS, Celery + Redis, Django Channels
- **App mobile** (citoyens) : React Native avec Expo
- **Dashboard web** (agents, modérateurs, admins) : React
- **Bot** : Telegram (bonus)

> Le modèle de données et le contrat d'API de référence sont dans [`docs/api-contract.md`](docs/api-contract.md),
> copie complète du document « Coupures.mr — Modèle de données et contrat d'API ».
> Depuis le **22 décembre**, le contrat est figé (v1.0) : tout changement passe par une issue avec l'étiquette `contrat-api`.

## Équipe

| Membre | Rôle | Dossier principal |
| --- | --- | --- |
| Mouhamed | Chef de projet, intégration, temps réel, bot Telegram | `backend/apps/bot`, `backend/apps/realtime`, `docker-compose.yml` |
| Nane | Backend : comptes, rôles, abonnements, Swagger | `backend/apps/accounts` |
| Khyarhom | Backend : signalements, incidents, coupures programmées, modération | `backend/apps/incidents` |
| Oussama | Python et données : PostGIS, regroupement, statistiques, estimation, notifications | `backend/apps/geo`, `backend/apps/stats`, `backend/apps/notifications` |
| Eminou | Mobile : signalement, carte, hors ligne | `mobile/` |
| Hassen | Mobile : comptes, abonnements, notifications, arabe/français | `mobile/` |
| Abdellahi | Dashboard web | `web/` |

## Structure

```
coupures-mr/
├── backend/            API Django (Python 3.12)
│   ├── config/         réglages, URL, Celery, ASGI
│   └── apps/
│       ├── accounts/       User, Device, Subscription
│       ├── geo/            Neighborhood
│       ├── incidents/      Report, Incident, Confirmation, IncidentEvent, ScheduledOutage
│       ├── notifications/  Notification
│       ├── stats/          statistiques (pas de table)
│       ├── realtime/       WebSocket
│       └── bot/            TelegramLink
├── mobile/             app Expo (à initialiser, voir mobile/README.md)
├── web/                dashboard React (à initialiser, voir web/README.md)
├── docs/               modèle de données, contrat d'API, fausses données (mocks)
└── docker-compose.yml  PostGIS, Redis, API, Celery
```

## Démarrer le backend

Il faut Docker et Docker Compose.

```bash
cp .env.example .env
docker compose up --build
# dans un autre terminal :
docker compose exec api python manage.py migrate
docker compose exec api python manage.py load_neighborhoods   # contours des quartiers (© OpenStreetMap, ODbL)
docker compose exec api python manage.py createsuperuser
```

- API : http://localhost:8000/api/v1/
- Swagger : http://localhost:8000/api/docs/
- Admin Django : http://localhost:8000/admin/

Le mobile et le web n'ont pas besoin du backend pour commencer : ils utilisent les fausses données de [`docs/mocks/`](docs/mocks/), qui ont exactement la forme du contrat d'API.

## Planning

| Phase | Dates | Jalon |
| --- | --- | --- |
| 0. Préparation | 20 – 23 déc. | Contrat d'API figé le 22 déc. (v1.0) |
| 1. Niveau 1 : le cœur | 24 – 31 déc. | Démo interne le 31 déc. |
| 2. Niveau 2 : solide | 1 – 7 janv. | Démo interne le 7 janv. |
| 3. Niveau 3 : bonus | 8 – 13 janv. | **Gel du code le 13 janv.** |
| 4. Finition | 14 – 18 janv. | Répétition le 17, rendu le 18 janv. |

Chaque phase est un jalon (milestone) GitHub. Les tâches sont suivies dans le tableau GitHub Projects du dépôt.

## Règles de travail

Voir [CONTRIBUTING.md](CONTRIBUTING.md) : une branche par tâche, une pull request relue par une autre personne, jamais de push direct sur `main`.
