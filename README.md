# Coupures.mr

Plateforme participative pour signaler, suivre et anticiper les coupures d'eau et d'électricité en Mauritanie.

Projet de module — Supnum, Licence 3 DSI — groupe de 7 membres — **rendu le 18 janvier 2027**.

- **Backend** : Python, Django REST Framework, GeoDjango + PostGIS, Celery + Redis, Django Channels
- **App mobile** (citoyens) : React Native avec Expo
- **Dashboard web** (agents, modérateurs, admins) : React
- **Bot** : Telegram (bonus)

> Le modèle de données et le contrat d'API de référence sont dans [`docs/api-contract.md`](docs/api-contract.md),
> copie complète du document « Coupures.mr — Modèle de données et contrat d'API ».
> Depuis le **22 décembre**, le contrat est figé (version actuelle : v1.1.1) : tout changement passe par une issue avec l'étiquette `contrat-api`.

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
├── mobile/             app Expo (React Native), voir mobile/README.md
├── web/                dashboard React (Vite), voir web/README.md
├── docs/               modèle de données, contrat d'API, fausses données (mocks)
└── docker-compose.yml  PostGIS, Redis, API, Celery
```

## Démarrer le backend

Il faut Docker et Docker Compose (sous Windows : Docker Desktop, voir [Problèmes connus sous Windows](#problèmes-connus-sous-windows)).

```bash
cp .env.example .env
docker compose up --build
# dans un autre terminal :
docker compose exec api python manage.py migrate
docker compose exec api python manage.py load_neighborhoods   # contours des quartiers (© OpenStreetMap, ODbL)
docker compose exec api python manage.py seed_demo --password "votre-mot-de-passe"   # données de démo (facultatif)
docker compose exec api python manage.py createsuperuser
```

- API : http://localhost:8000/api/v1/
- Swagger : http://localhost:8000/api/docs/
- Admin Django : http://localhost:8000/admin/

Le premier `docker compose up --build` télécharge les images et installe GDAL : comptez **5 à 10 minutes**. Les lancements suivants prennent quelques secondes.
`createsuperuser` demande un **numéro de téléphone** (pas un nom d'utilisateur), un nom complet et un mot de passe.

### Comptes de démo

`seed_demo` crée ces comptes, tous avec le mot de passe donné à `--password` :

| Téléphone | Rôle | À utiliser pour |
| --- | --- | --- |
| `+22220000001` | Admin | dashboard et admin Django |
| `+22220000002` | Modératrice | dashboard |
| `+22220000003` | Agent SOMELEC (électricité) | dashboard |
| `+22220000004` | Agent SNDE (eau) | dashboard |
| `+22220000101` à `+22220000138` | Citoyens | app mobile ; le premier est abonné à 3 quartiers et a des notifications |
| `+22220000139` | Citoyen suspect | un signalement douteux à rejeter depuis la modération |
| `+22220000140` | Citoyen bloqué | sa connexion est refusée (`account_blocked`) |

Choisissez **votre propre mot de passe**. Sans `--password`, la commande utilise `demo12345` en local : il est écrit dans ce dépôt, donc public, et l'API est ouverte à tout le Wi-Fi. Avec `DJANGO_DEBUG=0`, `--password` est obligatoire.

### Vérifier que tout marche

| Vérification | Résultat attendu |
| --- | --- |
| `docker compose ps` | `db` en `Up (healthy)`, `redis`, `api` et `worker` en `Up` |
| `docker compose exec api python manage.py migrate` | une suite de `OK`, sans erreur |
| http://localhost:8000/api/docs/ | la page Swagger s'affiche (il faut Internet) |
| http://localhost:8000/api/v1/neighborhoods/ | la liste des quartiers en JSON, après `load_neighborhoods` |
| http://localhost:8000/admin/ | la page de connexion de l'admin s'affiche |

http://localhost:8000/api/v1/ répond **404** : c'est normal, cette adresse n'est que le préfixe des routes. Les routes non codées répondent aussi 404 ; chaque `backend/apps/*/urls.py` liste celles qui restent « À faire ».

La page Swagger charge son interface depuis Internet (cdn.jsdelivr.net) : sans connexion, elle reste blanche, mais l'API marche.

### Tester sur un vrai téléphone

Pour un téléphone, `localhost` est le téléphone lui-même : il faut passer par l'IP du PC. Le PC et le téléphone doivent être sur le même Wi-Fi.

1. Trouvez l'IP du PC : `ipconfig` sous Windows (ligne *Adresse IPv4*), `hostname -I` sous Linux, `ipconfig getifaddr en0` sous macOS. Exemple : `192.168.1.20`.
2. Dans `.env`, ajoutez-la à `DJANGO_ALLOWED_HOSTS`, sinon Django répond **400** (`DisallowedHost`) :
   `DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,api,192.168.1.20`
3. Relancez `docker compose up -d` : il recrée l'API avec le nouveau `.env` (`restart` ne le relit pas).
4. Dans le navigateur du téléphone, ouvrez `http://192.168.1.20:8000/api/docs/`. Si la page ne répond pas, autorisez le port 8000 dans le pare-feu du PC.
5. Donnez la même IP à l'app : voir [`mobile/README.md`](mobile/README.md#choisir-ladresse-de-lapi).

L'IP peut changer quand le PC se reconnecte au Wi-Fi : refaites alors les étapes 1 à 3 et 5.

### Problèmes connus sous Windows

Vérifié le 23 décembre sous Windows 11 avec Docker Desktop (moteur WSL 2), depuis PowerShell et Git Bash.

- **Docker Desktop doit tourner sur WSL 2.** Installez WSL avec `wsl --install` (PowerShell en administrateur), redémarrez, puis dans Docker Desktop cochez *Settings → General → Use the WSL 2 based engine*. Si Docker Desktop dit que la virtualisation est désactivée, activez-la dans le BIOS (*Intel VT-x* ou *AMD-V / SVM*).
- **`cp` n'existe pas dans l'invite de commandes (cmd).** Utilisez PowerShell ou Git Bash, où `cp .env.example .env` marche. Dans cmd : `copy .env.example .env`.
- **Port déjà utilisé** (`port is already allocated` ou `Ports are not available: exposing port TCP 127.0.0.1:5432`). Souvent un PostgreSQL installé sur Windows, ou un autre projet Docker. Trouvez qui tient le port avec `netstat -ano | findstr :5432`, puis arrêtez ce service (`services.msc`) ou ce conteneur (`docker ps`). Même chose pour `6379` (Redis) et `8000` (API).
- **`the input device is not a TTY` dans Git Bash** (sur `createsuperuser`). Préfixez la commande par `winpty` : `winpty docker compose exec api python manage.py createsuperuser`, ou lancez-la depuis PowerShell.
- **Fins de ligne (CRLF).** Avec `core.autocrlf=true` (réglage par défaut de Git pour Windows), les fichiers sont en CRLF sur le disque. Ce n'est pas un problème pour Python ni pour `.env`. Mais un script `.sh` lancé dans un conteneur doit rester en LF, sinon il échoue avec `/bin/sh^M: bad interpreter`. Dans VS Code, choisissez `LF` en bas à droite de la fenêtre avant d'enregistrer le script (ou installez l'extension *EditorConfig*, qui applique la règle LF de `.editorconfig`).
- **Rechargement automatique.** Une modification d'un fichier `.py` sous Windows recharge bien l'API (`... changed, reloading.` dans les logs). Si ce n'est pas le cas, relancez avec `docker compose restart api`.
- **Repartir de zéro** (base cassée, migrations en désordre) : `docker compose down -v` supprime le volume de la base, puis relancez `up` et `migrate`.

Le mobile et le web n'ont pas besoin du backend pour commencer : ils utilisent les fausses données de [`docs/mocks/`](docs/mocks/), qui ont exactement la forme du contrat d'API.

## Lancer la démo

Le scénario : un citoyen signale une coupure sur le téléphone, elle apparaît sur la carte de l'app et dans le dashboard. Il faut Docker, Node.js **22.13 ou plus récent** (Node 24 : 24.3 ou plus récent), et un téléphone sur le **même Wi-Fi** que le PC.

Dans les exemples, `192.168.1.20` est l'IP du PC : remplacez-la par la vôtre (`ipconfig` sous Windows, voir [Tester sur un vrai téléphone](#tester-sur-un-vrai-téléphone)).

### 1. Backend

À la racine du dépôt :

```bash
cp .env.example .env    # seulement si .env n'existe pas encore
```

Dans `.env`, ajoutez l'IP du PC : `DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,api,192.168.1.20`. Puis :

```bash
docker compose up --build
# dans un autre terminal :
docker compose exec api python manage.py migrate
docker compose exec api python manage.py load_neighborhoods
docker compose exec api python manage.py seed_demo --password "votre-mot-de-passe"
```

Relancez `seed_demo` juste avant la démo : les dates sont calculées par rapport à maintenant. La commande remplace les données des comptes de démo, et leur mot de passe.

### 2. Dashboard web

Dans un autre terminal :

```bash
cd web
cp .env.example .env    # VITE_API_URL=http://localhost:8000/api/v1
npm ci
npm run dev
```

Ouvrez http://localhost:5173 **sur le PC du backend** et connectez-vous avec un compte admin, modérateur ou agent ([comptes de démo](#comptes-de-démo)). Sans `VITE_API_URL`, le dashboard affiche de fausses données : la liste doit montrer plus de 80 incidents, pas 2.

### 3. App mobile

Dans un autre terminal :

```bash
cd mobile
cp .env.example .env    # puis mettre l'IP du PC dans EXPO_PUBLIC_API_BASE_URL
npm ci
npx expo start
```

Dans `mobile/.env` : `EXPO_PUBLIC_API_BASE_URL=http://192.168.1.20:8000/api/v1` et `EXPO_PUBLIC_USE_MOCKS=false`.

Installez sur le téléphone la version d'Expo Go qui correspond au SDK du projet (**SDK 58**, voir `expo` dans `mobile/package.json`) depuis https://expo.dev/go, puis scannez le QR code affiché dans le terminal. Détails et problèmes courants : [`mobile/README.md`](mobile/README.md#installer-et-lancer).

### 4. Vérifier le scénario

1. Sur le téléphone, connectez-vous avec le compte **citoyen** : les autres rôles ne peuvent pas signaler.
2. Envoyez un signalement (5 par heure au maximum et par compte).
3. L'incident apparaît sur la carte de l'app et dans la liste du dashboard, après rechargement de la page. S'il y a déjà une coupure du même type à côté, le signalement la rejoint au lieu d'en créer une nouvelle.

### Sous Windows

- Dans l'invite de commandes (cmd), remplacez `cp` par `copy`. Les autres commandes sont les mêmes.
- Si PowerShell refuse `npm` ou `npx` (`l'exécution de scripts est désactivée sur ce système`), utilisez `npm.cmd` et `npx.cmd`, ou Git Bash.
- Si le pare-feu Windows demande une autorisation pour Docker ou Node.js, acceptez pour les **réseaux privés**. Le téléphone utilise les ports `8000` (API) et `8081` (Expo).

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
