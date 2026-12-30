# Contrat d'API et modèle de données — Coupures.mr

**Version 1.1.1 du 30 décembre 2026** (v1.0 figée le 22 décembre 2026, voir « Historique des versions »). Ce fichier reprend en entier le document « Coupures.mr — Modèle de données et contrat d'API » et sert de référence au groupe. Un changement passe par une issue avec le modèle « Changement du contrat d'API » (étiquette `contrat-api`) : Mouhamed décide, puis ce fichier et `docs/mocks/` sont mis à jour dans la même PR.

## Historique des versions

| Version | Date | Changement |
| --- | --- | --- |
| 1.1.1 | 30 décembre 2026 | Suite de l’issue #72. Route 35 : renvoie la forme de `author` avec `blocked_reason` en plus, au lieu d’un `User` complet, donc sans numéro de téléphone. Route 13 : débloquer un compte remet `blocked_reason` à `null`. Route 34 : la baisse de fiabilité est un réglage du serveur |
| 1.1 | 30 décembre 2026 | Issue #72. Routes 33 et 34 : `author` ajouté au `Report`, sans numéro de téléphone. Routes 12, 13 et 35 : `blocked_reason` ajouté au `User`. Les autres routes ne changent pas |
| 1.0 | 22 décembre 2026 | Contrat figé |

## Résumé

Ce document fixe les 11 tables de la base et les 45 routes de l’API de Coupures.mr. Il est figé depuis le 22 décembre (version actuelle : v1.1.1) : désormais, le mobile (Eminou, Hassen) et le web (Abdellahi) codent avec de fausses données qui ont exactement cette forme, sans attendre le backend.

Règles de travail :

- Toute question passe par une issue GitHub, pas par WhatsApp, pour garder une trace.
- Depuis le gel, un changement du contrat se demande dans une issue GitHub Projects (étiquette `contrat-api`) et Mouhamed tranche.
- Le backend expose ce contrat dans Swagger (`/api/docs/`) : c’est la référence vivante une fois le code écrit.

## Modèle de données

La base compte 11 tables, dans PostgreSQL avec PostGIS. Les noms de tables et de champs sont en anglais (`snake_case`), comme le code Django ; les descriptions sont en français. Toutes les tables ont un `id` entier auto-incrémenté et des dates en UTC (`timestamptz`). Coordonnées en WGS 84 (SRID 4326).

Relations : chaque clé étrangère est indiquée dans la colonne Type des tableaux ci-dessous (`FK → Table`). Les seules relations plusieurs à plusieurs sont `ScheduledOutage` ↔ `Neighborhood`.

User et Incident sont les deux centres : presque toutes les autres tables pointent vers l’un ou l’autre.

### 1. `User` — utilisateur (Nane)

| Champ | Type | Règle |
| --- | --- | --- |
| phone | varchar(20) | unique, sert d’identifiant de connexion |
| password | varchar | haché par Django |
| full_name | varchar(120) | obligatoire |
| role | enum | `citizen` · `agent` · `moderator` · `admin`, défaut `citizen` |
| operator | enum, nullable | `somelec` · `snde`, seulement pour un agent |
| language | enum | `ar` · `fr`, défaut `fr` |
| reliability | decimal(3,2) | score de fiabilité de 0 à 1, défaut 1.00 |
| is_blocked | bool | défaut false, bloqué par un modérateur |
| blocked_reason | varchar(280), nullable | motif donné par le modérateur (route 35), remis à `null` au déblocage (route 13) |
| created_at | timestamptz | auto |

### 2. `Neighborhood` — quartier (Oussama)

| Champ | Type | Règle |
| --- | --- | --- |
| name_fr / name_ar | varchar(100) | les deux obligatoires |
| moughataa | varchar(100) | ex. Tevragh Zeina, Ksar |
| city | varchar(60) | défaut Nouakchott |
| area | MultiPolygon | contour du quartier |
| center | Point | pour placer le nom sur la carte |

### 3. `Report` — signalement (Khyarhom)

| Champ | Type | Règle |
| --- | --- | --- |
| client_id | uuid | unique, créé par le téléphone : évite les doublons au retour du réseau |
| user | FK → User | auteur |
| type | enum | `water` · `power` |
| location | Point | GPS, ou centre du quartier choisi |
| neighborhood | FK → Neighborhood | calculé à partir de `location` |
| incident | FK → Incident, nullable | rempli par le regroupement |
| photo | image, nullable | 5 Mo maximum |
| comment | varchar(280) | facultatif |
| status | enum | `pending` · `attached` · `rejected` |
| rejection_reason | varchar(280), nullable | motif donné par le modérateur (route 34) |
| reported_at | timestamptz | heure sur le téléphone (peut être ancienne si hors ligne) |
| created_at | timestamptz | heure d’arrivée au serveur |

### 4. `Incident` — coupure regroupée (Khyarhom, regroupement : Oussama)

| Champ | Type | Règle |
| --- | --- | --- |
| type | enum | `water` · `power` |
| neighborhood | FK → Neighborhood | quartier principal |
| center | Point | centre des signalements |
| status | enum | voir « Cycle de vie d’un incident » |
| severity | enum | `low` · `medium` · `high`, selon le nombre de personnes (signalements + « Moi aussi ») : low de 1 à 4, medium de 5 à 9, high à partir de 10 |
| reports_count | int | mis à jour à chaque signalement rattaché |
| assigned_agent | FK → User, nullable | agent qui l’a pris en charge |
| scheduled_outage | FK → ScheduledOutage, nullable | si la coupure était prévue |
| started_at | timestamptz | premier signalement |
| estimated_end_at | timestamptz, nullable | estimation de durée (niveau 3) |
| resolved_at | timestamptz, nullable | fin de la coupure |

### 5. `Confirmation` — « Moi aussi » et « C’est revenu » (Khyarhom)

| Champ | Type | Règle |
| --- | --- | --- |
| incident | FK → Incident |  |
| user | FK → User |  |
| kind | enum | `still_out` (« Moi aussi ») · `restored` (« C’est revenu ») |
| created_at | timestamptz |  |

Un utilisateur ne confirme qu’une fois chaque sorte par incident : unique (`incident`, `user`, `kind`).

### 6. `IncidentEvent` — historique d’un incident (Khyarhom)

| Champ | Type | Règle |
| --- | --- | --- |
| incident | FK → Incident |  |
| actor | FK → User, nullable | vide quand le système agit seul |
| from_status / to_status | enum |  |
| note | varchar(280) | facultatif |
| created_at | timestamptz |  |

### 7. `ScheduledOutage` — coupure programmée (Khyarhom)

| Champ | Type | Règle |
| --- | --- | --- |
| operator | enum | `somelec` · `snde` |
| type | enum | `water` · `power` |
| title / description | varchar |  |
| neighborhoods | M2M → Neighborhood | un ou plusieurs quartiers |
| start_at / end_at | timestamptz | `end_at` après `start_at` |
| created_by | FK → User | un agent |
| is_cancelled | bool | défaut false |

### 8. `Subscription` — abonnement à un quartier (Nane)

| Champ | Type | Règle |
| --- | --- | --- |
| user | FK → User |  |
| neighborhood | FK → Neighborhood | unique avec `user` |
| types | enum | `water` · `power` · `both` |
| notify_end | bool | prévenir aussi au retour, défaut true |

### 9. `Device` — téléphone pour les notifications push (Nane)

| Champ | Type | Règle |
| --- | --- | --- |
| user | FK → User |  |
| expo_token | varchar(255) | unique |
| platform | enum | `android` · `ios` |

### 10. `Notification` — historique des notifications (Oussama, envoi par Celery)

| Champ | Type | Règle |
| --- | --- | --- |
| user | FK → User | destinataire |
| kind | enum | incident_confirmed · incident_resolved · scheduled_published · scheduled_cancelled |
| incident | FK → Incident, nullable |  |
| scheduled_outage | FK → ScheduledOutage, nullable | rempli pour scheduled_published et scheduled_cancelled |
| title / body | varchar | dans la langue de l’utilisateur |
| sent_at / read_at | timestamptz | `read_at` nullable |

### 11. `TelegramLink` — lien avec le bot (Mouhamed)

| Champ | Type | Règle |
| --- | --- | --- |
| user | FK → User | unique |
| chat_id | bigint | unique |
| linked_at | timestamptz |  |

## Cycle de vie d’un incident

Un incident a 5 statuts. Le serveur refuse toute autre transition avec une erreur 409, et chaque changement écrit une ligne dans `IncidentEvent`.

| Transition | Qui ou quoi |
| --- | --- |
| `reported` → `confirmed` | automatique : 3 personnes (signalements ou « Moi aussi ») |
| `confirmed` → `in_progress` | un agent de l'opérateur le prend en charge |
| `in_progress` → `resolved` | l'agent le clôt, ou automatique : 3 « C'est revenu » |
| `confirmed` → `resolved` | automatique : 3 « C'est revenu », même sans agent |
| `reported`, `confirmed`, `in_progress` → `rejected` | un modérateur (faux signalement) |

Règles automatiques, fixées au gel. Le rayon, la durée et les seuils sont des réglages du serveur (settings Django) : les changer ne change pas l’API.

- **Rattachement :** un nouveau signalement rejoint un incident actif (`reported`, `confirmed` ou `in_progress`) du même type, à moins de 500 m, commencé il y a moins de 2 h. Sinon il crée un incident. Un incident `resolved` ou `rejected` ne reçoit plus de signalement.
- **Heure utilisée :** le regroupement compare `reported_at`. Un signalement dont `reported_at` a plus de 12 h à son arrivée est refusé (400) ; un `reported_at` dans le futur est remplacé par `created_at`.
- **Passage à confirmé :** 3 personnes différentes au total, auteurs de signalements et « Moi aussi » confondus. L’auteur d’un signalement qui fait aussi « Moi aussi » ne compte qu’une fois.
- **Fermeture automatique :** 3 « C’est revenu » de personnes différentes, tous plus récents que le dernier « Moi aussi », font passer un incident `confirmed` ou `in_progress` à `resolved`.
- **Rejet :** un modérateur peut passer un incident `reported`, `confirmed` ou `in_progress` à `rejected` par la route 27.
- **Baisse de fiabilité :** rejeter un signalement (route 34) baisse `reliability` de son auteur. Le montant est un réglage du serveur, choisi par le responsable backend de #28. Les valeurs de `docs/mocks/moderation.json` ne sont qu’un exemple : le web affiche la valeur reçue, sans la calculer.
- **Confirmation impossible :** « Moi aussi » ou « C’est revenu » sur un incident `resolved` ou `rejected` répond 409.
- **Opérateur d’un incident :** `power` relève de `somelec`, `water` de `snde`. Un agent n’agit que sur les incidents de son opérateur.
- **Coupure programmée :** un incident est lié à une coupure programmée non annulée du même type, qui couvre son quartier et dont la plage contient `started_at`.
- **Compteurs :** `still_out_count` et `restored_count` sont calculés à partir de la table Confirmation.

## Conventions de l’API

Toutes les routes commencent par `/api/v1/`, parlent JSON et suivent les mêmes règles.

| Sujet | Règle |
| --- | --- |
| Authentification | JWT : `Authorization: Bearer <access>`. Jeton d’accès valable 30 min, jeton de rafraîchissement 7 jours |
| Noms | `snake_case` partout, comme les champs de la base |
| Dates | ISO 8601 en UTC : `2026-12-24T18:05:00Z`. Le téléphone affiche l’heure locale (UTC+0 en Mauritanie) |
| Coordonnées | `lat` et `lng` en degrés décimaux dans le JSON ; GeoJSON (`lng, lat`) pour la route de carte (19), le contour d’un quartier (15) et sa saisie (17 et 18) |
| Langue | En-tête `Accept-Language: ar` ou `fr` : les messages et noms de quartiers reviennent dans cette langue |
| Pagination | `?page=2&page_size=20` (100 au maximum). Réponse : `{"count", "next", "previous", "results"}` |
| Envoi de photo | `multipart/form-data` sur la création de signalement avec photo (sans photo, JSON accepté) ; tout le reste en `application/json` |
| Limite d’envoi | 5 signalements par utilisateur et par heure ; au-delà, `429`. Un renvoi du même client_id (réponse 200) ne compte pas |

Règles de forme, fixées au gel :

- **Slash final :** toutes les routes finissent par `/` (`/api/v1/reports/`), comme Django REST Framework l’attend. Les tableaux de routes les écrivent sans, pour rester lisibles.
- **Clés étrangères :** une clé étrangère s’écrit `xxx_id` avec l’id seul (`incident_id`, `assigned_agent_id`, `scheduled_outage_id`). Deux exceptions : `neighborhood`, renvoyé comme objet `{ "id", "name" }` parce que tous les écrans l’affichent, et `author`, renvoyé comme objet par les routes de modération 33 et 34 seulement.
- **Listes paginées :** routes 12, 21, 23, 28, 33 et 36, au format de la ligne Pagination. Les routes 8, 14, 25, 40 et 41 renvoient un tableau simple.
- **Noms de quartier :** les réponses publiques donnent `name` dans la langue d’Accept-Language ; les routes admin 17 et 18 reçoivent et renvoient `name_fr` et `name_ar`.
- **Compte bloqué :** la connexion (route 2) et toute route connectée répondent 403 avec le code `account_blocked`.
- **Hors périmètre (v1.0 à v1.1.1) :** code SMS, changement et oubli du mot de passe, déliaison de Telegram. Personne ne les code avant une issue `contrat-api` acceptée.

Toutes les erreurs ont la même forme, pour que le mobile et le web les affichent avec un seul composant :

```json
{
  "error": {
    "code": "invalid_transition",
    "message": "Un incident résolu ne peut pas être pris en charge.",
    "fields": {}
  }
}
```

| Code HTTP | Quand |
| --- | --- |
| 400 | Données invalides : `fields` dit quel champ et pourquoi |
| 401 | Jeton absent ou expiré : le client rafraîchit puis réessaie une fois |
| 403 | Rôle insuffisant, ou compte bloqué |
| 404 | Objet introuvable |
| 409 | Changement de statut interdit, ou doublon |
| 429 | Trop de signalements |

Le champ `code` prend une de ces valeurs, et le mobile et le web les testent par leur nom :

| code | HTTP | Quand |
| --- | --- | --- |
| `validation_error` | 400 | Donnée invalide, y compris un signalement hors de tout quartier ou trop ancien ; `fields` dit lequel |
| `not_authenticated` | 401 | Pas de jeton |
| `token_expired` | 401 | Jeton d’accès expiré : rafraîchir puis réessayer une fois |
| `forbidden` | 403 | Rôle insuffisant |
| `account_blocked` | 403 | Compte bloqué par un modérateur |
| `not_found` | 404 | Objet introuvable |
| `invalid_transition` | 409 | Changement de statut interdit, ou confirmation sur un incident fermé |
| `duplicate` | 409 | Déjà abonné, déjà confirmé |
| `rate_limited` | 429 | Plus de 5 signalements dans l’heure |

## Contrat d’API

L’API compte 45 routes REST et un canal temps réel, réparties entre 4 membres du backend. Dans la colonne « Qui » : *Public* = sans compte, *Connecté* = tout utilisateur connecté, puis les rôles autorisés, et seulement eux. Les objets `User`, `Report`, `Incident` et tous les autres objets renvoyés sont décrits dans « Exemples JSON ».

### Comptes, téléphones et abonnements — Nane

| # | Méthode et route | Qui | Entrée | Sortie |
| --- | --- | --- | --- | --- |
| 1 | `POST /auth/register` | Public | `phone`, `password`, `full_name`, `language` | 201 : `user`, `access`, `refresh` |
| 2 | `POST /auth/login` | Public | `phone`, `password` | 200 : `user`, `access`, `refresh` |
| 3 | `POST /auth/refresh` | Public | `refresh` | 200 : `access` |
| 4 | `GET /auth/me` | Connecté | — | `User` |
| 5 | `PATCH /auth/me` | Connecté | `full_name`, `language` | `User` |
| 6 | `POST /devices` | Connecté | `expo_token`, `platform` | 201 (200 si déjà connu) : Device, avec l’id à garder pour la route 7 |
| 7 | `DELETE /devices/{id}` | Connecté | — | 204, à la déconnexion |
| 8 | `GET /subscriptions` | Connecté | — | liste de `Subscription` |
| 9 | `POST /subscriptions` | Connecté | `neighborhood_id`, `types`, `notify_end` | 201 ; 409 si déjà abonné |
| 10 | `PATCH /subscriptions/{id}` | Connecté | `types`, `notify_end` | `Subscription` |
| 11 | `DELETE /subscriptions/{id}` | Connecté | — | 204 |
| 12 | `GET /admin/users` | Admin | `?role=&search=` | liste paginée de `User` avec `blocked_reason` |
| 13 | `PATCH /admin/users/{id}` | Admin | `role`, `operator`, `is_blocked` | `User` avec `blocked_reason` ; `is_blocked: false` remet `blocked_reason` à `null` |

### Quartiers et carte — Oussama

| # | Méthode et route | Qui | Entrée | Sortie |
| --- | --- | --- | --- | --- |
| 14 | `GET /neighborhoods` | Public | `?city=` | liste : `id`, `name`, `moughataa`, `center` |
| 15 | `GET /neighborhoods/{id}` | Public | `?with_area=true` | quartier, avec son contour en GeoJSON si demandé |
| 16 | `GET /neighborhoods/locate` | Public | `?lat=&lng=` | le quartier qui contient ce point ; 404 si aucun |
| 17 | `POST /admin/neighborhoods` | Admin | `name_fr`, `name_ar`, `moughataa`, `city`, `area` (GeoJSON) | 201 |
| 18 | `PATCH /admin/neighborhoods/{id}` | Admin | mêmes champs | quartier |
| 19 | `GET /incidents/map` | Public | `?bbox=lng1,lat1,lng2,lat2&type=` | GeoJSON `FeatureCollection` des incidents actifs |

### Signalements et incidents — Khyarhom

| # | Méthode et route | Qui | Entrée | Sortie |
| --- | --- | --- | --- | --- |
| 20 | `POST /reports` | Citoyen | `client_id`, `type`, `lat` + `lng` ou `neighborhood_id`, `comment`, `photo`, `reported_at` | 201 : `report` + `incident` ; 200 si ce `client_id` existe déjà ; 429 |
| 21 | `GET /reports/mine` | Connecté | — | liste paginée de `Report` |
| 22 | `GET /reports/{id}` | Auteur, Modérateur, Admin | — | `Report` |
| 23 | `GET /incidents` | Public | `?status=&type=&neighborhood=&active=true` | liste paginée d’`Incident` |
| 24 | `GET /incidents/{id}` | Public | — | `Incident` |
| 25 | `GET /incidents/{id}/events` | Public | — | historique (`IncidentEvent`) |
| 26 | `POST /incidents/{id}/confirmations` | Citoyen | `kind` : `still_out` ou `restored` | 201 : `Incident` à jour ; 409 si déjà fait |
| 27 | `PATCH /incidents/{id}/status` | Agent, Admin ; Modérateur pour rejected seulement | `status`, `note` | `Incident` ; 409 si transition interdite |

### Coupures programmées et modération — Khyarhom

| # | Méthode et route | Qui | Entrée | Sortie |
| --- | --- | --- | --- | --- |
| 28 | `GET /scheduled-outages` | Public | `?from=&to=&neighborhood=&type=` | liste |
| 29 | `GET /scheduled-outages/{id}` | Public | — | coupure programmée |
| 30 | `POST /scheduled-outages` | Agent, Admin | `type`, `title`, `description`, `neighborhood_ids`, `start_at`, `end_at`, operator (admin seulement) | 201 ; l’opérateur vient du compte de l’agent ; un admin envoie aussi operator |
| 31 | `PATCH /scheduled-outages/{id}` | Agent (auteur), Admin | mêmes champs | coupure programmée |
| 32 | `POST /scheduled-outages/{id}/cancel` | Agent (auteur), Admin | — | `is_cancelled: true`, abonnés prévenus |
| 33 | `GET /moderation/reports` | Modérateur, Admin | `?status=pending&suspect=true` | liste paginée de `Report` avec `author` ; suspect = fiabilité de l’auteur sous 0,50 |
| 34 | `POST /moderation/reports/{id}/reject` | Modérateur, Admin | `reason` | `Report` avec `author` ; fiabilité de l’auteur baissée (montant réglable côté serveur) |
| 35 | `POST /moderation/users/{id}/block` | Modérateur, Admin | `reason` | `id`, `full_name`, `reliability`, `is_blocked: true`, `blocked_reason` ; sans numéro de téléphone |

### Notifications, statistiques et estimation — Oussama

| # | Méthode et route | Qui | Entrée | Sortie |
| --- | --- | --- | --- | --- |
| 36 | `GET /notifications` | Connecté | `?unread=true` | liste paginée |
| 37 | `POST /notifications/{id}/read` | Connecté | — | 204 |
| 38 | `POST /notifications/read-all` | Connecté | — | 204 |
| 39 | `GET /stats/overview` | Public | `?from=&to=` | nombre d’incidents, heures de coupure, durée moyenne, par type |
| 40 | `GET /stats/neighborhoods` | Public | `?from=&to=&type=` | classement des quartiers par heures de coupure |
| 41 | `GET /stats/hours` | Public | `?type=` | nombre de coupures par heure de la journée (0 à 23) |
| 42 | `GET /stats/export.csv` | Agent, Modérateur, Admin | `?from=&to=` | fichier CSV des incidents |
| 43 | `GET /incidents/{id}/estimate` | Public | — | `estimated_end_at`, `confidence` (`low` · `medium` · `high`) |

### Bot Telegram et temps réel — Mouhamed

| # | Méthode et route | Qui | Entrée | Sortie |
| --- | --- | --- | --- | --- |
| 44 | `POST /telegram/link-code` | Connecté | — | code à 6 chiffres, valable 10 min, à envoyer au bot |
| 45 | `POST /telegram/webhook` | Telegram seulement | message Telegram | 200 ; vérifie le jeton secret de Telegram |
| WS | `ws://…/ws/incidents/?token=<access>` | Public (jeton facultatif) | — | messages en direct, voir « Exemples JSON » |

## Exemples JSON

Ces exemples sont la forme exacte des réponses : les fausses données du mobile et du web doivent les copier à l’identique. Les valeurs sont inventées pour l’exemple.

### `User`

```json
{
  "id": 12,
  "phone": "+22236000000",
  "full_name": "Aicha Mint Ahmed",
  "role": "citizen",
  "operator": null,
  "language": "ar",
  "reliability": 1.0,
  "is_blocked": false,
  "created_at": "2026-12-24T09:12:00Z"
}
```

Les routes 12 et 13 (admins) ajoutent `blocked_reason` : le motif donné à la route 35, ou `null`. Quand un admin débloque un compte par la route 13 (`is_blocked: false`), `blocked_reason` est remis à `null`. Les routes 1, 2, 4 et 5 ne le renvoient jamais. La route 35 ne renvoie pas un `User`, voir « Bloquer un compte ».

```json
{
  "id": 12,
  "phone": "+22236000000",
  "full_name": "Aicha Mint Ahmed",
  "role": "citizen",
  "operator": null,
  "language": "ar",
  "reliability": 1.0,
  "is_blocked": true,
  "blocked_reason": "Faux signalements répétés",
  "created_at": "2026-12-24T09:12:00Z"
}
```

### Envoyer un signalement : `POST /reports`

Le téléphone crée `client_id` au moment où l’utilisateur appuie, même sans réseau. S’il renvoie deux fois le même `client_id`, le serveur répond 200 avec le signalement déjà créé, sans doublon.

```json
{
  "client_id": "7f1c2a9e-4b1d-4c55-9a0e-2f6d1b3c8e10",
  "type": "power",
  "lat": 18.1012,
  "lng": -15.9785,
  "comment": "Plus de courant depuis 20 h",
  "reported_at": "2026-12-24T20:04:00Z"
}
```

Réponse 201 :

```json
{
  "report": { "id": 301, "client_id": "7f1c2a9e-4b1d-4c55-9a0e-2f6d1b3c8e10", "status": "attached", "incident_id": 88 },
  "incident": { "id": 88, "status": "reported", "reports_count": 2 }
}
```

### `Incident`

```json
{
  "id": 88,
  "type": "power",
  "status": "confirmed",
  "severity": "medium",
  "neighborhood": { "id": 4, "name": "Tevragh Zeina" },
  "center": { "lat": 18.1015, "lng": -15.9790 },
  "reports_count": 4,
  "still_out_count": 6,
  "restored_count": 0,
  "assigned_agent_id": null,
  "scheduled_outage_id": null,
  "started_at": "2026-12-24T20:01:00Z",
  "estimated_end_at": "2026-12-24T22:10:00Z",
  "resolved_at": null,
  "my_confirmation": "still_out"
}
```

`my_confirmation` vaut `null`, `still_out` ou `restored` selon ce que l’utilisateur connecté a déjà fait : le mobile l’utilise pour griser le bouton.

### Report : routes 21, 22, 33 et 34

```json
{
  "id": 301,
  "client_id": "7f1c2a9e-4b1d-4c55-9a0e-2f6d1b3c8e10",
  "type": "power",
  "lat": 18.1012,
  "lng": -15.9785,
  "neighborhood": { "id": 4, "name": "Tevragh Zeina" },
  "incident_id": 88,
  "photo": "https://coupures.mr/media/reports/301.jpg",
  "comment": "Plus de courant depuis 20 h",
  "status": "attached",
  "rejection_reason": null,
  "reported_at": "2026-12-24T20:04:00Z",
  "created_at": "2026-12-24T20:04:12Z"
}
```

`photo` vaut null sans photo. `status` vaut `pending` seulement si le regroupement n’a pas encore tourné : le mobile l’affiche « en cours ».

Les routes de modération 33 et 34 renvoient le même objet avec `author` en plus :

```json
"author": { "id": 12, "full_name": "Aicha Mint Ahmed", "reliability": 1.0, "is_blocked": false }
```

`author.id` est l’id à envoyer à la route 35. `author` ne contient pas le numéro de téléphone. Dans la réponse de la route 34, `author.reliability` est la valeur déjà baissée ; le montant de la baisse est un réglage du serveur. Les routes 21 et 22 ne renvoient pas `author`, même à un modérateur.

### Bloquer un compte : `POST /moderation/users/{id}/block`

La réponse a la forme de `author` (routes 33 et 34) avec `blocked_reason` en plus. Elle ne contient pas le numéro de téléphone, ni les autres champs de `User`.

```json
{
  "id": 12,
  "full_name": "Aicha Mint Ahmed",
  "reliability": 1.0,
  "is_blocked": true,
  "blocked_reason": "Faux signalements répétés"
}
```

### Liste paginée : exemple de GET /incidents

```json
{
  "count": 42,
  "next": "https://coupures.mr/api/v1/incidents/?page=3&page_size=20",
  "previous": "https://coupures.mr/api/v1/incidents/?page=1&page_size=20",
  "results": [ { "id": 88, "type": "power", "status": "confirmed" } ]
}
```

`results` contient des objets complets, de la même forme que leur exemple (ici Incident, abrégé pour la lecture).

### Neighborhood : routes 14, 15 et 16

```json
{
  "id": 4,
  "name": "Tevragh Zeina",
  "moughataa": "Tevragh Zeina",
  "city": "Nouakchott",
  "center": { "lat": 18.1015, "lng": -15.9790 }
}
```

Avec `?with_area=true`, la route 15 ajoute `"area"`, un MultiPolygon GeoJSON (lng, lat).

### ScheduledOutage : routes 28 à 32

```json
{
  "id": 17,
  "operator": "somelec",
  "type": "power",
  "title": "Travaux sur le réseau",
  "description": "Remplacement d’un transformateur.",
  "neighborhoods": [ { "id": 4, "name": "Tevragh Zeina" }, { "id": 6, "name": "Ksar" } ],
  "start_at": "2026-12-28T08:00:00Z",
  "end_at": "2026-12-28T12:00:00Z",
  "created_by_id": 7,
  "is_cancelled": false
}
```

### IncidentEvent : route 25

```json
{
  "id": 512,
  "incident_id": 88,
  "actor_id": 7,
  "from_status": "confirmed",
  "to_status": "in_progress",
  "note": "Équipe envoyée",
  "created_at": "2026-12-24T20:30:00Z"
}
```

`actor_id` vaut null quand le système change le statut seul.

### Subscription et Device : routes 6 et 8 à 10

```json
{ "id": 9, "neighborhood": { "id": 4, "name": "Tevragh Zeina" }, "types": "both", "notify_end": true }
```

```json
{ "id": 31, "expo_token": "ExponentPushToken[xxxxxxxxxxxxxxxxxxxxxx]", "platform": "android" }
```

### Notification : route 36

```json
{
  "id": 1204,
  "kind": "incident_confirmed",
  "incident_id": 88,
  "scheduled_outage_id": null,
  "title": "Coupure d’électricité à Tevragh Zeina",
  "body": "6 personnes signalent une coupure depuis 20 h 01.",
  "sent_at": "2026-12-24T20:10:00Z",
  "read_at": null
}
```

Une notification part dans 4 cas, vers les abonnés du quartier et du type : incident confirmé (`incident_confirmed`), incident résolu si `notify_end` est vrai (`incident_resolved`), coupure programmée publiée (`scheduled_published`) ou annulée (`scheduled_cancelled`).

### Statistiques : routes 39, 40 et 41

```json
{
  "from": "2026-12-01",
  "to": "2026-12-31",
  "power": { "incidents": 37, "outage_hours": 112.5, "average_duration_minutes": 182 },
  "water": { "incidents": 14, "outage_hours": 61.0, "average_duration_minutes": 261 }
}
```

```json
[ { "neighborhood": { "id": 4, "name": "Tevragh Zeina" }, "incidents": 9, "outage_hours": 27.5 } ]
```

```json
[ { "hour": 0, "incidents": 3 }, { "hour": 1, "incidents": 1 } ]
```

La route 40 trie par `outage_hours`, du plus grand au plus petit. La route 41 renvoie toujours 24 lignes, de 0 à 23, à l’heure de Nouakchott (UTC+0).

### Estimation, code Telegram et carte : routes 43, 44 et 19

```json
{ "incident_id": 88, "estimated_end_at": "2026-12-24T22:10:00Z", "confidence": "medium" }
```

```json
{ "code": "482913", "expires_at": "2026-12-24T20:20:00Z" }
```

```json
{
  "type": "FeatureCollection",
  "features": [
    {
      "type": "Feature",
      "geometry": { "type": "Point", "coordinates": [-15.9790, 18.1015] },
      "properties": { "id": 88, "type": "power", "status": "confirmed", "severity": "medium", "reports_count": 4, "started_at": "2026-12-24T20:01:00Z" }
    }
  ]
}
```

### Temps réel : messages du WebSocket

Le serveur envoie un message à chaque changement d’incident. Le client met à jour la carte sans recharger.

```json
{
  "event": "incident.updated",
  "data": { "id": 88, "status": "in_progress", "reports_count": 5, "center": { "lat": 18.1015, "lng": -15.9790 } }
}
```

| `event` | Quand |
| --- | --- |
| `incident.created` | Un nouvel incident apparaît |
| `incident.updated` | Nouveau signalement rattaché, confirmation ou changement de statut |
| `incident.resolved` | L’incident passe à `resolved` ou `rejected` : le client le retire de la carte |

## Permissions par rôle

Le backend vérifie ces droits sur chaque route et répond 403 sinon. Les comptes agent, modérateur et admin ne signalent pas : ce sont des comptes de travail.

| Action | Citoyen | Agent | Modérateur | Admin |
| --- | --- | --- | --- | --- |
| Voir carte, incidents, statistiques | oui | oui | oui | oui |
| Signaler, « Moi aussi », « C’est revenu » | oui | non | non | non |
| S’abonner à des quartiers | oui | oui | oui | oui |
| Prendre en charge, résoudre un incident | non | oui, son opérateur seulement | non | oui |
| Publier une coupure programmée | non | oui, son opérateur seulement | non | oui |
| Exporter en CSV | non | oui | oui | oui |
| Rejeter un signalement ou un incident, bloquer un compte | non | non | oui | oui |
| Gérer les rôles et les quartiers | non | non | non | oui |

## Décisions prises au gel

Les 4 questions encore ouvertes avant le gel sont tranchées ainsi pour la v1.0 :

1. **Contours des quartiers :** on garde la forme MultiPolygon. Pour la démo, Oussama dessine les contours à la main ; une vraie source pourra les remplacer plus tard sans changer l’API.
2. **Seuil de confirmation :** 3 personnes distinctes au total, signalements et « Moi aussi » confondus.
3. **Regroupement :** 500 m et 2 h, réglables côté serveur sans changer l’API.
4. **Connexion :** téléphone et mot de passe seulement. Pas de code SMS en v1.0.
