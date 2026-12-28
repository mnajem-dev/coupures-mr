# App mobile — Eminou et Hassen

App des citoyens, en React Native avec Expo.

## Installer et lancer

Il faut Node.js **22.13 ou plus récent** (Node 24 : 24.3 ou plus récent) et le backend lancé (voir [Lancer la démo](../README.md#lancer-la-démo)), sauf avec les [fausses données](#travailler-sans-le-backend).

```bash
cd mobile
cp .env.example .env    # dans cmd (Windows) : copy .env.example .env
npm ci
npx expo start
```

1. **Avant `npx expo start`**, mettez l'IP du PC dans `.env` : voir [Choisir l'adresse de l'API](#choisir-ladresse-de-lapi).
2. Installez **Expo Go** sur le téléphone, dans la version du SDK du projet : **SDK 58** (`expo` dans `package.json`). https://expo.dev/go donne la bonne version pour Android et pour iPhone.
3. Mettez le téléphone sur le **même Wi-Fi** que le PC.
4. Scannez le QR code du terminal : avec Expo Go sur Android, avec l'appareil photo sur iPhone.
5. Pour signaler, connectez-vous avec un compte citoyen ([comptes de démo](../README.md#comptes-de-démo)) ou créez un compte.

| Problème | Solution |
| --- | --- |
| « Project is incompatible with this version of Expo Go » | Expo Go n'est pas en SDK 58 : installez la version de https://expo.dev/go |
| Le QR code ne charge rien | même Wi-Fi ? Autorisez Node.js (port 8081) dans le pare-feu du PC |
| L'app s'ouvre, mais la carte ne charge pas | ouvrez `http://<ip-du-pc>:8000/api/docs/` sur le téléphone, puis vérifiez l'IP dans `mobile/.env` et `DJANGO_ALLOWED_HOSTS` |

Autres commandes : `npm test` (tests) et `npx tsc --noEmit` (types).

### Pas encore disponible

- Sur l'écran de signalement : GPS et photo. On choisit le quartier dans une liste.
- Sur le détail d'un incident : « Moi aussi » et « C'est revenu ».
- Abonnements : l'écran existe, mais le backend n'a pas encore les routes `/subscriptions/`. Il ne marche qu'avec les fausses données.
- Notifications push.

## Répartition

| Eminou | Hassen |
| --- | --- |
| Écran de signalement (type, GPS, photo, commentaire) | Inscription, connexion, profil |
| Carte en direct des incidents | Abonnements aux quartiers |
| Détail d'un incident, « Moi aussi », « C'est revenu » | Notifications push (Expo) |
| Mode hors ligne : file d'attente des signalements | Arabe et français, affichage RTL |

Fixez ensemble, **avant d'écrire les écrans**, la structure des dossiers (`app/`, `src/api/`, `src/components/`, `src/i18n/`) et la navigation.

## Travailler sans le backend

Avec `EXPO_PUBLIC_USE_MOCKS=true`, le client API (`src/api/`) répond avec les fausses données de `src/api/mocks/`, copiées de `../docs/mocks/`. Avec `false`, il appelle le backend, sans changer les écrans.

## Choisir l'adresse de l'API

```bash
cp .env.example .env    # puis modifier .env, qui n'est jamais commité
npx expo start --clear  # relancer après chaque changement de .env
```

| App lancée sur | `EXPO_PUBLIC_API_BASE_URL` |
| --- | --- |
| vrai téléphone | `http://<ip-du-pc>:8000/api/v1` |
| émulateur Android | `http://10.0.2.2:8000/api/v1` |
| simulateur iOS | `http://localhost:8000/api/v1` (valeur par défaut) |

Pour un vrai téléphone ou l'émulateur Android, ajoutez aussi l'IP (ou `10.0.2.2`) à `DJANGO_ALLOWED_HOSTS` : voir [Tester sur un vrai téléphone](../README.md#tester-sur-un-vrai-téléphone).

## Points à ne pas rater

- Chaque signalement reçoit un `client_id` (UUID) **au moment où l'utilisateur appuie**, même hors ligne. Le renvoyer deux fois ne crée pas de doublon.
- L'arabe s'affiche de droite à gauche dès la première version (`I18nManager.forceRTL`), pas à la fin.
