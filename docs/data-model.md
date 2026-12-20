# Modèle de données — Coupures.mr

11 tables dans PostgreSQL + PostGIS. Le code de référence est dans les fichiers `models.py` :

| Table | Rôle | Fichier | Responsable |
| --- | --- | --- | --- |
| `User` | utilisateur, rôle, opérateur, fiabilité | `backend/apps/accounts/models.py` | Nane |
| `Subscription` | abonnement à un quartier | `backend/apps/accounts/models.py` | Nane |
| `Device` | téléphone pour les notifications push | `backend/apps/accounts/models.py` | Nane |
| `Neighborhood` | quartier, contour et centre | `backend/apps/geo/models.py` | Oussama |
| `Report` | signalement d'un citoyen | `backend/apps/incidents/models.py` | Khyarhom |
| `Incident` | coupure regroupée | `backend/apps/incidents/models.py` | Khyarhom |
| `Confirmation` | « Moi aussi » et « C'est revenu » | `backend/apps/incidents/models.py` | Khyarhom |
| `IncidentEvent` | historique des statuts | `backend/apps/incidents/models.py` | Khyarhom |
| `ScheduledOutage` | coupure programmée | `backend/apps/incidents/models.py` | Khyarhom |
| `Notification` | alerte envoyée | `backend/apps/notifications/models.py` | Oussama |
| `TelegramLink` | lien avec le bot | `backend/apps/bot/models.py` | Mouhamed |

Le détail des champs, le schéma des relations et le cycle de vie sont dans le document partagé « Coupures.mr — Modèle de données et contrat d'API ».

Un changement de modèle = une migration (`python manage.py makemigrations`) dans la même PR. La CI échoue si une migration manque.
