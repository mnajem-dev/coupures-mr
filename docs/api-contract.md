# Contrat d'API — Coupures.mr

Copie de travail du document partagé « Coupures.mr — Modèle de données et contrat d'API ». **Figé le 23 décembre 2026.** Un changement après cette date passe par une issue `contrat-api`, et ce fichier, le document et `docs/mocks/` sont mis à jour dans la même PR.

## Conventions

| Sujet | Règle |
| --- | --- |
| URL de base | `/api/v1/` |
| Authentification | JWT : `Authorization: Bearer <access>`. Accès 30 min, rafraîchissement 7 jours |
| Noms | `snake_case` partout |
| Dates | ISO 8601 en UTC : `2026-12-24T18:05:00Z` |
| Coordonnées | `lat`, `lng` en degrés décimaux ; GeoJSON (`lng, lat`) seulement pour la route 19 |
| Langue | `Accept-Language: ar` ou `fr` |
| Pagination | `?page=2&page_size=20` (100 max). Réponse : `{"count", "next", "previous", "results"}` |
| Photo | `multipart/form-data` sur la route 20 ; le reste en JSON |
| Limite | 5 signalements par utilisateur et par heure, sinon `429` |

Erreurs, toujours sous cette forme :

```json
{ "error": { "code": "invalid_transition", "message": "Un incident résolu ne peut pas être pris en charge.", "fields": {} } }
```

`400` données invalides · `401` jeton absent ou expiré · `403` rôle insuffisant ou compte bloqué · `404` introuvable · `409` transition interdite ou doublon · `429` trop de signalements.

## Routes

*Public* = sans compte · *Connecté* = tout utilisateur connecté.

### Comptes, téléphones, abonnements — Nane (`apps/accounts`)

| # | Route | Qui | Entrée | Sortie |
| --- | --- | --- | --- | --- |
| 1 | `POST /auth/register` | Public | `phone`, `password`, `full_name`, `language` | 201 : `user`, `access`, `refresh` |
| 2 | `POST /auth/login` | Public | `phone`, `password` | `user`, `access`, `refresh` |
| 3 | `POST /auth/refresh` | Public | `refresh` | `access` |
| 4 | `GET /auth/me` | Connecté | — | `User` |
| 5 | `PATCH /auth/me` | Connecté | `full_name`, `language` | `User` |
| 6 | `POST /devices` | Connecté | `expo_token`, `platform` | 201 (200 si déjà connu) |
| 7 | `DELETE /devices/{expo_token}` | Connecté | — | 204 |
| 8 | `GET /subscriptions` | Connecté | — | liste |
| 9 | `POST /subscriptions` | Connecté | `neighborhood_id`, `types`, `notify_end` | 201 ; 409 si déjà abonné |
| 10 | `PATCH /subscriptions/{id}` | Connecté | `types`, `notify_end` | abonnement |
| 11 | `DELETE /subscriptions/{id}` | Connecté | — | 204 |
| 12 | `GET /admin/users` | Admin | `?role=&search=` | liste paginée |
| 13 | `PATCH /admin/users/{id}` | Admin | `role`, `operator`, `is_blocked` | `User` |

### Quartiers et carte — Oussama (`apps/geo`)

| # | Route | Qui | Entrée | Sortie |
| --- | --- | --- | --- | --- |
| 14 | `GET /neighborhoods` | Public | `?city=` | `id`, `name`, `moughataa`, `center` |
| 15 | `GET /neighborhoods/{id}` | Public | `?with_area=true` | quartier (+ contour GeoJSON) |
| 16 | `GET /neighborhoods/locate` | Public | `?lat=&lng=` | quartier qui contient le point ; 404 sinon |
| 17 | `POST /admin/neighborhoods` | Admin | `name_fr`, `name_ar`, `moughataa`, `city`, `area` | 201 |
| 18 | `PATCH /admin/neighborhoods/{id}` | Admin | mêmes champs | quartier |
| 19 | `GET /incidents/map` | Public | `?bbox=lng1,lat1,lng2,lat2&type=` | GeoJSON des incidents actifs |

### Signalements et incidents — Khyarhom (`apps/incidents`)

| # | Route | Qui | Entrée | Sortie |
| --- | --- | --- | --- | --- |
| 20 | `POST /reports` | Citoyen | `client_id`, `type`, `lat`+`lng` ou `neighborhood_id`, `comment`, `photo`, `reported_at` | 201 : `report` + `incident` ; 200 si `client_id` connu ; 429 |
| 21 | `GET /reports/mine` | Connecté | — | liste paginée |
| 22 | `GET /reports/{id}` | Auteur, Modérateur | — | `Report` |
| 23 | `GET /incidents` | Public | `?status=&type=&neighborhood=&active=true` | liste paginée |
| 24 | `GET /incidents/{id}` | Public | — | `Incident` |
| 25 | `GET /incidents/{id}/events` | Public | — | historique |
| 26 | `POST /incidents/{id}/confirmations` | Citoyen | `kind` : `still_out` ou `restored` | 201 : `Incident` ; 409 si déjà fait |
| 27 | `PATCH /incidents/{id}/status` | Agent | `status`, `note` | `Incident` ; 409 si transition interdite |

### Coupures programmées et modération — Khyarhom (`apps/incidents`)

| # | Route | Qui | Entrée | Sortie |
| --- | --- | --- | --- | --- |
| 28 | `GET /scheduled-outages` | Public | `?from=&to=&neighborhood=&type=` | liste |
| 29 | `GET /scheduled-outages/{id}` | Public | — | coupure programmée |
| 30 | `POST /scheduled-outages` | Agent | `type`, `title`, `description`, `neighborhood_ids`, `start_at`, `end_at` | 201 |
| 31 | `PATCH /scheduled-outages/{id}` | Agent (auteur) | mêmes champs | coupure programmée |
| 32 | `POST /scheduled-outages/{id}/cancel` | Agent (auteur) | — | `is_cancelled: true` |
| 33 | `GET /moderation/reports` | Modérateur | `?status=pending&suspect=true` | liste paginée |
| 34 | `POST /moderation/reports/{id}/reject` | Modérateur | `reason` | `Report` |
| 35 | `POST /moderation/users/{id}/block` | Modérateur | `reason` | `User` |

### Notifications, statistiques, estimation — Oussama (`apps/notifications`, `apps/stats`)

| # | Route | Qui | Entrée | Sortie |
| --- | --- | --- | --- | --- |
| 36 | `GET /notifications` | Connecté | `?unread=true` | liste paginée |
| 37 | `POST /notifications/{id}/read` | Connecté | — | 204 |
| 38 | `POST /notifications/read-all` | Connecté | — | 204 |
| 39 | `GET /stats/overview` | Public | `?from=&to=` | nombre, heures, durée moyenne, par type |
| 40 | `GET /stats/neighborhoods` | Public | `?from=&to=&type=` | classement par heures de coupure |
| 41 | `GET /stats/hours` | Public | `?type=` | coupures par heure (0 à 23) |
| 42 | `GET /stats/export.csv` | Agent | `?from=&to=` | CSV |
| 43 | `GET /incidents/{id}/estimate` | Public | — | `estimated_end_at`, `confidence` |

### Bot et temps réel — Mouhamed (`apps/bot`, `apps/realtime`)

| # | Route | Qui | Entrée | Sortie |
| --- | --- | --- | --- | --- |
| 44 | `POST /telegram/link-code` | Connecté | — | code à 6 chiffres, 10 min |
| 45 | `POST /telegram/webhook` | Telegram | message | 200 |
| WS | `ws://<hôte>/ws/incidents/?token=<access>` | Public | — | `incident.created` · `incident.updated` · `incident.resolved` |

## Cycle de vie d'un incident

`reported` → `confirmed` (auto : 3 signalements ou « Moi aussi ») → `in_progress` (un agent de l'opérateur) → `resolved` (l'agent, ou auto : 3 « C'est revenu »).
`confirmed` → `resolved` directement avec 3 « C'est revenu ». `reported`, `confirmed`, `in_progress` → `rejected` (modérateur). Toute autre transition : `409`.

Regroupement (à valider) : même type, moins de 500 m, commencé il y a moins de 2 h. Réglages dans `backend/config/settings.py`.

## Exemples JSON

Voir [`docs/mocks/`](mocks/) : chaque fichier a exactement la forme de la réponse de l'API.
