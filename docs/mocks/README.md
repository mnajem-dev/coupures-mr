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
