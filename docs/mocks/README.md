# Fausses données

Chaque fichier a exactement la forme d'une réponse de l'API (voir `../api-contract.md`). Les valeurs sont inventées, et les coordonnées des quartiers sont approximatives : elles servent seulement aux maquettes et aux tests de l'interface.

| Fichier | Route |
| --- | --- |
| `auth_login.json` | 2 `POST /auth/login` |
| `neighborhoods.json` | 14 `GET /neighborhoods` |
| `incidents.json` | 23 `GET /incidents` |
| `incidents_map.geojson` | 19 `GET /incidents/map` |
| `report_create.json` | 20 `POST /reports` (requête et réponse) |
| `ws_messages.json` | WebSocket `/ws/incidents/` |
| `error_409.json` | forme commune des erreurs |

Les identifiants des quartiers sont ceux que `load_neighborhoods` donne sur une base vide (Arafat 1, Dar Naim 2, El Mina 3, Ksar 4…). Une base remplie autrement peut en avoir d'autres : une app lit toujours l'identifiant dans la route 14, elle ne l'écrit jamais en dur.
