# Règles de travail

Ces règles évitent que 7 personnes se marchent dessus. Elles sont courtes : respectez-les toutes.

## 1. Une tâche = une issue

- Toute tâche existe comme issue dans le tableau GitHub Projects, avec un responsable, une étiquette et un jalon.
- Avant de commencer, passez l'issue en **En cours** dans le tableau. Une seule issue en cours à la fois par personne.

## 2. Une issue = une branche

Nom de branche : `<type>/<numéro>-<description-courte>`

```
feat/12-inscription-connexion
fix/34-carte-crash-android
docs/5-contrat-api
```

Types : `feat` (fonctionnalité), `fix` (correction), `docs`, `chore` (outillage, config), `test`.

```bash
git switch main
git pull
git switch -c feat/12-inscription-connexion
```

## 3. Des commits clairs

Format : `<type>(<partie>): <ce qui change>`, en français, au présent.

```
feat(accounts): ajoute l'inscription par téléphone
fix(mobile): corrige l'envoi hors ligne en double
```

Parties : `accounts`, `geo`, `incidents`, `notifications`, `stats`, `realtime`, `bot`, `mobile`, `web`, `docker`, `docs`.

## 4. Pull request et relecture

- Ouvrez une pull request vers `main` dès que la tâche marche, avec `Closes #<numéro>` dans la description : l'issue se fermera toute seule.
- **Une autre personne relit et approuve** avant la fusion. Personne ne fusionne sa propre PR sans relecture.
- La CI (tests du backend) doit être verte.
- Fusion en **Squash and merge**, puis supprimez la branche.
- Une PR reste petite : moins de 400 lignes changées si possible. Une grosse tâche se coupe en plusieurs PR.

Relecteurs conseillés :

| Partie | Relit |
| --- | --- |
| backend (Nane, Khyarhom, Oussama) | un autre membre du backend, ou Mouhamed |
| mobile (Eminou, Hassen) | l'autre membre du mobile |
| web (Abdellahi) | Mouhamed |
| docker, CI, bot, temps réel (Mouhamed) | Nane |

## 5. Le contrat d'API est figé depuis le 22 décembre (version actuelle : v1.1.1)

- Le backend respecte exactement les routes et les formats de `docs/api-contract.md`.
- Le mobile et le web codent avec les fausses données de `docs/mocks/` en attendant le backend.
- Un changement du contrat : ouvrez une issue avec le modèle « Changement du contrat d'API ». Mouhamed décide, puis `docs/api-contract.md` et les mocks sont mis à jour dans la même PR.

## 6. Gel du code le 13 janvier

Après le 13 janvier, seules les corrections de bugs sont fusionnées. Une fonctionnalité non terminée est retirée de la démo.

## 7. Secrets

Ne commitez jamais `.env`, un mot de passe ou un jeton (Telegram, Expo). Utilisez `.env.example` pour documenter une nouvelle variable.
