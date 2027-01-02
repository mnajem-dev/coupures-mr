"""Documentation Swagger (/api/docs/) : ce que drf-spectacular ne peut pas deviner — responsable : Nane.

Pour documenter une nouvelle route, ajoutez une entrée dans ROUTES : résumé, « Qui » du contrat,
exemples JSON de docs/api-contract.md et codes d'erreur propres à la route. Une route absente de ROUTES
reçoit quand même son groupe, l'en-tête Accept-Language et les erreurs de jeton.
Le type de la réponse se déclare dans la vue, avec @extend_schema(responses=...).
"""

DESCRIPTION = """
Signaler et suivre les coupures d'eau et d'électricité en Mauritanie.
La référence est le contrat d'API v1.1.1 (`docs/api-contract.md`).

### Se connecter dans cette page
1. Appelez `POST /api/v1/auth/register/` ou `POST /api/v1/auth/login/` et copiez `access` dans la réponse.
2. Cliquez sur **Authorize**, collez le jeton (sans `Bearer`) et validez.

Le jeton d'accès dure 30 minutes. Ensuite, `POST /api/v1/auth/refresh/` en donne un nouveau à partir
de `refresh`, valable 7 jours.

### Règles communes
- **Langue :** l'en-tête `Accept-Language` (`fr` ou `ar`) choisit la langue des noms de quartiers.
- **Dates :** ISO 8601 en UTC, par exemple `2026-12-24T18:05:00Z`.
- **Listes paginées :** `?page=2&page_size=20`, 100 par page au maximum.
- **Erreurs :** toujours `{"error": {"code", "message", "fields"}}`. Testez `code`, pas `message`.
"""

# Premier segment de l'URL → groupe affiché dans Swagger
TAGS = {
    "auth": "Comptes",
    "devices": "Appareils et abonnements",
    "subscriptions": "Appareils et abonnements",
    "neighborhoods": "Quartiers",
    "reports": "Signalements",
    "incidents": "Incidents",
    "scheduled-outages": "Coupures programmées",
    "moderation": "Modération",
    "notifications": "Notifications",
    "stats": "Statistiques",
    "telegram": "Telegram",
    "admin": "Administration",
}

# code → (HTTP, message d'exemple, fields d'exemple)
ERRORS = {
    "validation_error": (400, "Données invalides.", {"champ": ["Ce champ est obligatoire."]}),
    "not_authenticated": (401, "Informations d'authentification non fournies.", {}),
    "token_expired": (401, "Le jeton est invalide ou expiré.", {}),
    "forbidden": (403, "Vous n'avez pas la permission d'effectuer cette action.", {}),
    "account_blocked": (403, "Votre compte est bloqué.", {}),
    "not_found": (404, "Pas trouvé.", {}),
    "invalid_transition": (409, "Un incident résolu ne peut pas être pris en charge.", {}),
    "duplicate": (409, "Cet élément existe déjà.", {}),
    "rate_limited": (429, "Maximum 5 signalements par heure.", {}),
}

ERROR_DESCRIPTIONS = {
    400: "Données invalides : `fields` dit quel champ et pourquoi",
    401: "Jeton absent, invalide ou expiré",
    403: "Rôle insuffisant ou compte bloqué",
    404: "Objet introuvable",
    409: "Changement de statut interdit, ou doublon",
    429: "Trop de signalements",
}

ERROR_SCHEMA = {
    "type": "object",
    "description": "Forme commune de toutes les erreurs.",
    "properties": {
        "error": {
            "type": "object",
            "properties": {
                "code": {"type": "string", "enum": list(ERRORS)},
                "message": {"type": "string"},
                "fields": {"type": "object", "additionalProperties": {}},
            },
            "required": ["code", "message", "fields"],
        }
    },
    "required": ["error"],
}

ACCEPT_LANGUAGE = {
    "in": "header",
    "name": "Accept-Language",
    "schema": {"type": "string", "enum": ["fr", "ar"], "default": "fr"},
}

# Exemples du contrat
USER = {
    "id": 12,
    "phone": "+22236000000",
    "full_name": "Aicha Mint Ahmed",
    "role": "citizen",
    "operator": None,
    "language": "ar",
    "reliability": 1.0,
    "is_blocked": False,
    "created_at": "2026-12-24T09:12:00Z",
}
DEVICE = {"id": 31, "expo_token": "ExponentPushToken[xxxxxxxxxxxxxxxxxxxxxx]", "platform": "android"}
SUBSCRIPTION = {
    "id": 9,
    "neighborhood": {"id": 4, "name": "Tevragh Zeina"},
    "types": "both",
    "notify_end": True,
}
SESSION = {"user": USER, "access": "eyJ...jeton-d-acces", "refresh": "eyJ...jeton-de-rafraichissement"}
NEIGHBORHOOD = {
    "id": 4,
    "name": "Tevragh Zeina",
    "moughataa": "Tevragh Zeina",
    "city": "Nouakchott",
    "center": {"lat": 18.1015, "lng": -15.9790},
}
AREA = {
    "type": "MultiPolygon",
    "coordinates": [[[[-15.99, 18.09], [-15.96, 18.09], [-15.96, 18.12], [-15.99, 18.09]]]],
}
INCIDENT = {
    "id": 88,
    "type": "power",
    "status": "confirmed",
    "severity": "medium",
    "neighborhood": {"id": 4, "name": "Tevragh Zeina"},
    "center": {"lat": 18.1015, "lng": -15.9790},
    "reports_count": 4,
    "still_out_count": 6,
    "restored_count": 0,
    "assigned_agent_id": None,
    "scheduled_outage_id": None,
    "started_at": "2026-12-24T20:01:00Z",
    "estimated_end_at": "2026-12-24T22:10:00Z",
    "resolved_at": None,
    "my_confirmation": "still_out",
}
INCIDENT_EVENT = {
    "id": 512,
    "incident_id": 88,
    "actor_id": 7,
    "from_status": "confirmed",
    "to_status": "in_progress",
    "note": "Équipe envoyée",
    "created_at": "2026-12-24T20:30:00Z",
}
REPORT_INPUT = {
    "client_id": "7f1c2a9e-4b1d-4c55-9a0e-2f6d1b3c8e10",
    "type": "power",
    "lat": 18.1012,
    "lng": -15.9785,
    "comment": "Plus de courant depuis 20 h",
    "reported_at": "2026-12-24T20:04:00Z",
}
REPORT = {
    "id": 301,
    "client_id": "7f1c2a9e-4b1d-4c55-9a0e-2f6d1b3c8e10",
    "type": "power",
    "lat": 18.1012,
    "lng": -15.9785,
    "neighborhood": {"id": 4, "name": "Tevragh Zeina"},
    "incident_id": 88,
    "photo": "https://coupures.mr/media/reports/301.jpg",
    "comment": "Plus de courant depuis 20 h",
    "status": "attached",
    "rejection_reason": None,
    "reported_at": "2026-12-24T20:04:00Z",
    "created_at": "2026-12-24T20:04:12Z",
}
REPORT_CREATED = {
    "report": {
        "id": 301,
        "client_id": "7f1c2a9e-4b1d-4c55-9a0e-2f6d1b3c8e10",
        "status": "attached",
        "incident_id": 88,
    },
    "incident": {"id": 88, "status": "reported", "reports_count": 2},
}
SCHEDULED_OUTAGE = {
    "id": 17,
    "operator": "somelec",
    "type": "power",
    "title": "Travaux sur le réseau",
    "description": "Remplacement d’un transformateur.",
    "neighborhoods": [{"id": 4, "name": "Tevragh Zeina"}, {"id": 6, "name": "Ksar"}],
    "start_at": "2026-12-28T08:00:00Z",
    "end_at": "2026-12-28T12:00:00Z",
    "created_by_id": 7,
    "is_cancelled": False,
}
NOTIFICATION = {
    "id": 1204,
    "kind": "incident_confirmed",
    "incident_id": 88,
    "scheduled_outage_id": None,
    "title": "Coupure d’électricité à Tevragh Zeina",
    "body": "6 personnes signalent une coupure depuis 20 h 01.",
    "sent_at": "2026-12-24T20:10:00Z",
    "read_at": None,
}


def page(item):
    return {"count": 1, "next": None, "previous": None, "results": [item]}


# (méthode, route) → summary, who, description, request, response, errors
ROUTES = {
    # 1 à 5 - Comptes
    ("post", "/auth/register/"): {
        "summary": "Créer un compte citoyen",
        "who": "Public",
        "description": (
            "Le numéro est enregistré au format `+222XXXXXXXX` ; `36000000` et `36 00 00 00` sont acceptés. "
            "Mot de passe : 8 caractères au minimum. Un numéro déjà pris répond 409 `duplicate`."
        ),
        "request": {
            "phone": "+22236000000",
            "password": "motdepasse-solide-7",
            "full_name": "Aicha Mint Ahmed",
            "language": "ar",
        },
        "response": SESSION,
        "errors": ["validation_error", "duplicate"],
    },
    ("post", "/auth/login/"): {
        "summary": "Se connecter",
        "who": "Public",
        "description": "Un mauvais numéro ou mot de passe répond 401 `not_authenticated`.",
        "request": {"phone": "+22236000000", "password": "motdepasse-solide-7"},
        "response": SESSION,
        "errors": ["validation_error", "not_authenticated", "account_blocked"],
    },
    ("post", "/auth/refresh/"): {
        "summary": "Rafraîchir le jeton d'accès",
        "who": "Public",
        "description": "Si cette route répond 401, il faut se reconnecter.",
        "request": {"refresh": SESSION["refresh"]},
        "response": {"access": SESSION["access"]},
        "errors": ["validation_error", "not_authenticated", "token_expired", "account_blocked"],
    },
    ("get", "/auth/me/"): {"summary": "Mon profil", "who": "Connecté", "response": USER},
    ("patch", "/auth/me/"): {
        "summary": "Modifier mon nom ou ma langue",
        "who": "Connecté",
        "description": "Les autres champs envoyés sont ignorés.",
        "request": {"full_name": "Aicha Mint Ahmed", "language": "ar"},
        "response": USER,
        "errors": ["validation_error"],
    },
    # 6 à 11 - Téléphones et abonnements
    ("post", "/devices/"): {
        "summary": "Enregistrer un téléphone",
        "who": "Connecté",
        "description": (
            "Un jeton déjà connu répond 200 ; s'il était lié à un autre compte, il passe au compte connecté. "
            "Gardez `id` pour supprimer le téléphone à la déconnexion."
        ),
        "request": {"expo_token": DEVICE["expo_token"], "platform": "android"},
        "response": DEVICE,
        "errors": ["validation_error"],
    },
    ("delete", "/devices/{id}/"): {
        "summary": "Oublier un téléphone, à la déconnexion",
        "who": "Connecté",
        "errors": ["not_found"],
    },
    ("get", "/subscriptions/"): {"summary": "Mes abonnements", "who": "Connecté", "response": [SUBSCRIPTION]},
    ("post", "/subscriptions/"): {
        "summary": "S'abonner à un quartier",
        "who": "Connecté",
        "description": "Un seul abonnement par quartier (409 `duplicate`).",
        "request": {"neighborhood_id": 4, "types": "both", "notify_end": True},
        "response": SUBSCRIPTION,
        "errors": ["validation_error", "duplicate"],
    },
    ("patch", "/subscriptions/{id}/"): {
        "summary": "Modifier un abonnement",
        "who": "Connecté",
        "description": "`notify_end` : prévenir aussi au retour de l'eau ou du courant.",
        "request": {"types": "both", "notify_end": True},
        "response": SUBSCRIPTION,
        "errors": ["validation_error", "not_found"],
    },
    ("delete", "/subscriptions/{id}/"): {
        "summary": "Se désabonner",
        "who": "Connecté",
        "errors": ["not_found"],
    },
    # 12 et 13 - Administration des utilisateurs
    ("get", "/admin/users/"): {
        "summary": "Liste des utilisateurs",
        "who": "Admin",
        "description": "Du plus récent au plus ancien. `search` cherche dans le nom et le numéro de téléphone.",
        "response": page({**USER, "blocked_reason": None}),
        "errors": ["validation_error", "forbidden", "not_found"],
    },
    ("patch", "/admin/users/{id}/"): {
        "summary": "Changer le rôle, l'opérateur ou le blocage",
        "who": "Admin",
        "description": (
            "Un agent doit avoir un opérateur ; il est vidé pour les autres rôles. Débloquer un compte remet "
            "`blocked_reason` à null.\n\n"
            "Un admin ne peut ni changer son propre rôle, ni bloquer un compte admin (403 `forbidden`)."
        ),
        "request": {"role": "agent", "operator": "somelec"},
        "response": {**USER, "role": "agent", "operator": "somelec", "blocked_reason": None},
        "errors": ["validation_error", "forbidden", "not_found"],
    },
    # 14 à 16 - Quartiers
    ("get", "/neighborhoods/"): {
        "summary": "Liste des quartiers",
        "who": "Public",
        "response": [NEIGHBORHOOD],
        "errors": ["validation_error"],
    },
    ("get", "/neighborhoods/{id}/"): {
        "summary": "Détail d'un quartier",
        "who": "Public",
        "response": {**NEIGHBORHOOD, "area": AREA},
        "errors": ["validation_error", "not_found"],
    },
    ("get", "/neighborhoods/locate/"): {
        "summary": "Quartier qui contient un point GPS",
        "who": "Public",
        "response": NEIGHBORHOOD,
        "errors": ["validation_error", "not_found"],
    },
    # 39 à 41 - Statistiques (la route 42, en CSV, est décrite dans sa vue)
    ("get", "/stats/overview/"): {
        "summary": "Chiffres par type",
        "who": "Public",
        "description": (
            "Coupures `confirmed`, `in_progress` et `resolved` commencées dans la période. "
            "Une coupure en cours compte jusqu'à maintenant dans `outage_hours`."
        ),
        "response": {
            "from": "2026-12-01",
            "to": "2026-12-31",
            "power": {"incidents": 37, "outage_hours": 112.5, "average_duration_minutes": 182},
            "water": {"incidents": 14, "outage_hours": 61.0, "average_duration_minutes": 261},
        },
        "errors": ["validation_error"],
    },
    ("get", "/stats/neighborhoods/"): {
        "summary": "Quartiers classés par heures de coupure",
        "who": "Public",
        "description": "Seulement les quartiers touchés pendant la période.",
        "response": [
            {"neighborhood": {"id": 4, "name": "Tevragh Zeina"}, "incidents": 9, "outage_hours": 27.5},
        ],
        "errors": ["validation_error"],
    },
    ("get", "/stats/hours/"): {
        "summary": "Coupures par heure de la journée",
        "who": "Public",
        "description": "Toujours 24 lignes, de 0 à 23, à l'heure de Nouakchott.",
        "response": [{"hour": 0, "incidents": 3}, {"hour": 1, "incidents": 1}],
        "errors": ["validation_error"],
    },
    # 43 - Estimation
    ("get", "/incidents/{id}/estimate/"): {
        "summary": "Fin estimée d'une coupure",
        "who": "Public",
        "description": (
            "D'après la durée des coupures passées du même type, ou l'heure prévue si la coupure est programmée. "
            "`estimated_end_at` vaut `null` quand aucune coupure passée n'est comparable."
        ),
        "response": {"incident_id": 88, "estimated_end_at": "2026-12-24T22:10:00Z", "confidence": "medium"},
        "errors": ["not_found"],
    },
    # 20 à 22 - Signalements
    ("post", "/reports/"): {
        "summary": "Créer un signalement",
        "who": "Citoyen",
        "description": (
            "Envoyez `lat` et `lng`, ou `neighborhood_id`, mais pas les deux. Avec une photo (5 Mo au maximum), "
            "utilisez `multipart/form-data`. `reported_at` ne doit pas dater de plus de 12 h : changez la date de "
            "l'exemple avant d'essayer.\n\n"
            "Renvoyer le même `client_id` répond 200 avec le signalement déjà créé. "
            "Limite : 5 signalements par heure, puis 429."
        ),
        "request": REPORT_INPUT,
        "response": REPORT_CREATED,
        "errors": ["validation_error", "forbidden", "duplicate", "rate_limited"],
    },
    ("get", "/reports/mine/"): {
        "summary": "Mes signalements",
        "who": "Connecté",
        "response": page(REPORT),
        "errors": ["not_found"],
    },
    ("get", "/reports/{id}/"): {
        "summary": "Détail d'un signalement",
        "who": "Auteur, Modérateur, Admin",
        "response": REPORT,
        "errors": ["forbidden", "not_found"],
    },
    # 23 à 27 - Incidents
    ("get", "/incidents/"): {
        "summary": "Liste des incidents",
        "who": "Public",
        "description": "`active=true` garde les incidents `reported`, `confirmed` et `in_progress`.",
        "response": page(INCIDENT),
        "errors": ["validation_error", "not_found"],
    },
    ("get", "/incidents/{id}/"): {
        "summary": "Détail d'un incident",
        "who": "Public",
        "description": "`my_confirmation` est rempli seulement si un jeton est envoyé.",
        "response": INCIDENT,
        "errors": ["not_found"],
    },
    ("get", "/incidents/{id}/events/"): {
        "summary": "Historique d'un incident",
        "who": "Public",
        "description": "`actor_id` vaut null quand le système change le statut seul.",
        "response": [INCIDENT_EVENT],
        "errors": ["not_found"],
    },
    ("post", "/incidents/{id}/confirmations/"): {
        "summary": "« Moi aussi » ou « C'est revenu »",
        "who": "Citoyen",
        "description": (
            "`still_out` : « Moi aussi ». `restored` : « C'est revenu ». Une seule fois chacun par incident "
            "(409 `duplicate`). Un incident fermé répond 409 `invalid_transition`."
        ),
        "request": {"kind": "still_out"},
        "response": INCIDENT,
        "errors": ["validation_error", "forbidden", "not_found", "invalid_transition", "duplicate"],
    },
    ("patch", "/incidents/{id}/status/"): {
        "summary": "Changer le statut d'un incident",
        "who": "Agent (son opérateur seulement), Admin ; Modérateur pour `rejected` seulement",
        "request": {"status": "in_progress", "note": "Équipe envoyée"},
        "response": {**INCIDENT, "status": "in_progress", "assigned_agent_id": 7, "my_confirmation": None},
        "errors": ["validation_error", "forbidden", "not_found", "invalid_transition"],
    },
    # 28 et 31 - Coupures programmées
    ("get", "/scheduled-outages/"): {
        "summary": "Liste des coupures programmées",
        "who": "Public",
        "description": "`from` et `to` gardent les coupures qui chevauchent la période.",
        "response": page(SCHEDULED_OUTAGE),
        "errors": ["validation_error", "not_found"],
    },
    ("patch", "/scheduled-outages/{id}/"): {
        "summary": "Modifier une coupure programmée",
        "who": "Agent (auteur), Admin",
        "description": "Une coupure annulée répond 409 `invalid_transition`.",
        "request": {"start_at": "2026-12-28T08:00:00Z", "end_at": "2026-12-28T12:00:00Z"},
        "response": SCHEDULED_OUTAGE,
        "errors": ["validation_error", "forbidden", "not_found", "invalid_transition"],
    },
    # 36 à 38 - Notifications
    ("get", "/notifications/"): {
        "summary": "Mes notifications",
        "who": "Connecté",
        "response": page(NOTIFICATION),
        "errors": ["validation_error", "not_found"],
    },
    ("post", "/notifications/{id}/read/"): {
        "summary": "Marquer une notification comme lue",
        "who": "Connecté",
        "errors": ["not_found"],
    },
    ("post", "/notifications/read-all/"): {"summary": "Tout marquer comme lu", "who": "Connecté"},
}


def error_responses(codes):
    """Une réponse par code HTTP, avec un exemple par `code` du contrat."""
    responses = {}
    for code in codes:
        http_status, message, fields = ERRORS[code]
        response = responses.setdefault(
            str(http_status),
            {
                "description": ERROR_DESCRIPTIONS[http_status],
                "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Error"}, "examples": {}}},
            },
        )
        response["content"]["application/json"]["examples"][code] = {
            "value": {"error": {"code": code, "message": message, "fields": fields}}
        }
    return responses


def token_errors(security):
    if {} not in security:
        return ["not_authenticated", "token_expired", "account_blocked"]
    # Une route publique qui lit le jeton refuse un jeton expiré.
    return ["token_expired"] if len(security) > 1 else []


def document_operation(path, method, operation):
    route = ROUTES.get((method, path), {})
    segment = path.strip("/").split("/")[0]
    if segment in TAGS:
        operation["tags"] = [TAGS[segment]]
    if route:
        operation["summary"] = route["summary"]
        details = route.get("description") or operation.get("description")
        operation["description"] = "\n\n".join(filter(None, [f"**Qui :** {route['who']}", details]))

    operation.setdefault("parameters", []).append(ACCEPT_LANGUAGE)

    content = operation.get("requestBody", {}).get("content", {})
    # Le contrat parle JSON partout ; seul l'envoi d'une photo passe par multipart.
    content.pop("application/x-www-form-urlencoded", None)
    if "application/json" in content:
        if (method, path) != ("post", "/reports/"):
            content.pop("multipart/form-data", None)
        if "request" in route:
            content["application/json"]["example"] = route["request"]

    if "response" in route:
        for response in operation["responses"].values():
            for media in response.get("content", {}).values():
                media["example"] = route["response"]

    codes = dict.fromkeys([*route.get("errors", []), *token_errors(operation.get("security", [{}]))])
    # Une erreur décrite dans la vue avec @extend_schema reste prioritaire.
    operation["responses"] = {**error_responses(sorted(codes, key=list(ERRORS).index)), **operation["responses"]}
    operation["responses"] = dict(sorted(operation["responses"].items()))


def document_api(result, generator, request, public):
    """Branché dans SPECTACULAR_SETTINGS["POSTPROCESSING_HOOKS"]."""
    result["components"].setdefault("schemas", {})["Error"] = ERROR_SCHEMA
    for path, operations in result["paths"].items():
        for method, operation in operations.items():
            document_operation(path.removeprefix("/api/v1"), method, operation)
    return result
