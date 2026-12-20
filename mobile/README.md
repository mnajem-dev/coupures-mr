# App mobile — Eminou et Hassen

App des citoyens, en React Native avec Expo.

## Initialiser (une seule fois, par Eminou, dans une PR)

```bash
cd mobile
npx create-expo-app@latest . --template blank-typescript
npx expo install expo-router react-native-maps expo-location expo-image-picker expo-notifications \
  @react-native-async-storage/async-storage @react-native-community/netinfo
npm install i18next react-i18next uuid
```

## Répartition

| Eminou | Hassen |
| --- | --- |
| Écran de signalement (type, GPS, photo, commentaire) | Inscription, connexion, profil |
| Carte en direct des incidents | Abonnements aux quartiers |
| Détail d'un incident, « Moi aussi », « C'est revenu » | Notifications push (Expo) |
| Mode hors ligne : file d'attente des signalements | Arabe et français, affichage RTL |

Fixez ensemble, **avant d'écrire les écrans**, la structure des dossiers (`app/`, `src/api/`, `src/components/`, `src/i18n/`) et la navigation.

## Travailler sans le backend

Le client API (`src/api/`) lit d'abord les fichiers de `../docs/mocks/`. Quand le backend est prêt, on remplace par de vrais appels à `http://<ip-du-pc>:8000/api/v1/` sans changer les écrans.

## Points à ne pas rater

- Chaque signalement reçoit un `client_id` (UUID) **au moment où l'utilisateur appuie**, même hors ligne. Le renvoyer deux fois ne crée pas de doublon.
- L'arabe s'affiche de droite à gauche dès la première version (`I18nManager.forceRTL`), pas à la fin.
