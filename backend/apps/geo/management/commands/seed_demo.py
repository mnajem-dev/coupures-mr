"""Remplit la base avec des données de démo réalistes.

python manage.py seed_demo
python manage.py seed_demo --password "un-mot-de-passe"   (obligatoire si DJANGO_DEBUG=0)

Les dates sont calculées par rapport à maintenant : relancez la commande avant une démo pour avoir
des coupures récentes. Elle remplace alors les données des comptes de démo, et ne touche ni aux
autres comptes ni aux incidents auxquels ils ont participé par un signalement.
"""

import random
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.contrib.gis.geos import MultiPoint, Point
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Subscription, User
from apps.geo.models import Neighborhood
from apps.incidents.incident_views import calculate_severity
from apps.incidents.models import Confirmation, Incident, IncidentEvent, Operator, OutageType, Report, ScheduledOutage
from apps.notifications.messages import build_message, incident_context, outage_context
from apps.notifications.models import Notification
from apps.notifications.signals import KIND_BY_STATUS
from apps.notifications.tasks import find_subscriptions

DEFAULT_PASSWORD = "demo12345"
CITIZENS = 40
HISTORY_DAYS = 30
RESOLVED = 70
# Faux signalements rejetés des deux derniers citoyens : assez pour passer sous 0,50 de fiabilité.
FAKES_OF_SUSPECT, FAKES_OF_BLOCKED = 6, 7
NOTIFIED_DAYS = 7
# Incidents en cours, par type : au moins un de chaque statut actif sur la carte.
ACTIVE = ["reported", "reported", "confirmed", "confirmed", "in_progress", "in_progress"]

S = Incident.Status
STAFF = [
    # numéro, nom, rôle, opérateur
    ("+22220000001", "Admin Démo", User.Role.ADMIN, None),
    ("+22220000002", "Modératrice Démo", User.Role.MODERATOR, None),
    ("+22220000003", "Agent SOMELEC Démo", User.Role.AGENT, Operator.SOMELEC),
    ("+22220000004", "Agent SNDE Démo", User.Role.AGENT, Operator.SNDE),
]
FIRST_CITIZEN = 22220000101
DEMO_PHONES = [row[0] for row in STAFF] + [f"+{FIRST_CITIZEN + i}" for i in range(CITIZENS)]
OPERATOR_OF = {OutageType.POWER: Operator.SOMELEC, OutageType.WATER: Operator.SNDE}

MEN = ["Mohamed", "Ahmed", "Sidi", "Cheikh", "Moussa", "Brahim", "Abdallahi", "Yahya", "Amadou", "Ely"]
WOMEN = ["Aicha", "Mariem", "Fatimetou", "Khadijetou", "Zeinebou", "Oumou", "Salma", "Aminetou", "Vatma", "Coumba"]
FAMILIES = ["Ahmed", "Salem", "Sidi", "Mahmoud", "Cheikh", "Brahim", "Vall", "Abdallahi", "Bilal", "Mokhtar"]

# Lieux habités (© OpenStreetMap, ODbL) : les contours des quartiers débordent sur la mer et le désert.
PLACES = [
    (-15.9703, 18.1168),  # F-Nord
    (-15.9644, 18.1049),  # Ksar
    (-15.9765, 18.1105),  # E-Nord
    (-15.9944, 18.1089),  # Las Palmas
    (-15.9958, 18.1180),  # Centre Émetteur
    (-15.9771, 18.0650),  # El Mina
    (-16.0026, 18.0712),  # Sebkha
    (-15.9562, 18.0726),  # Carrefour
    (-15.9432, 18.0613),  # Elveloudja
    (-15.9657, 18.0623),  # Arafat secteur 1
    (-15.9439, 18.0760),  # Ten Sweilim
    (-15.9371, 18.0905),  # Zaatar
    (-15.9253, 18.0707),  # Bouhdida
    (-15.9099, 18.0724),  # Toujounine
    (-15.9303, 18.0362),  # Etterhil
    (-15.9553, 18.0107),  # Riyadh
    (-15.9335, 18.1373),  # Ain Ettalh
]
COMMENTS = {
    OutageType.POWER: [
        "Plus de courant depuis un moment",
        "Tout le quartier est dans le noir",
        "Coupure après une forte baisse de tension",
        "انقطاع الكهرباء في الحي",
        "لا توجد كهرباء منذ ساعة",
    ],
    OutageType.WATER: [
        "Pas d'eau au robinet",
        "Pression très faible puis plus rien",
        "Pas d'eau dans toute la rue",
        "انقطاع الماء منذ الصباح",
        "لا يوجد ماء في الحي",
    ],
}
# Poids de chaque heure de début (0 à 23) : électricité surtout le soir, eau surtout le matin.
HOURS = {
    OutageType.POWER: [2, 1, 1, 1, 1, 1, 2, 3, 3, 3, 4, 5, 6, 7, 7, 6, 5, 6, 9, 12, 12, 10, 7, 4],
    OutageType.WATER: [1, 1, 1, 1, 2, 5, 9, 11, 10, 8, 6, 5, 5, 4, 3, 3, 4, 5, 5, 4, 3, 2, 1, 1],
}
MEDIAN_MINUTES = {OutageType.POWER: 130, OutageType.WATER: 260}
DEGREES_PER_METER = 1 / 111_000

SCHEDULED = [
    # type, titre, description, jour (0 = aujourd'hui), heure de début, durée en heures, nombre de quartiers, annulée
    (OutageType.WATER, "Nettoyage d'un réservoir", "Prévoyez une réserve d'eau.", -5, 8, 6, 2, False),
    (OutageType.POWER, "Remplacement d'un transformateur", "", -2, 9, 4, 1, False),
    (OutageType.POWER, "Entretien du poste électrique", "Le courant peut revenir plus tôt.", 1, 9, 3, 2, False),
    (OutageType.WATER, "Réparation d'une conduite principale", "Pression faible après la reprise.", 2, 8, 8, 3, False),
    (OutageType.WATER, "Pose de nouvelles vannes", "Travaux reportés.", 3, 10, 4, 1, True),
    (OutageType.POWER, "Renforcement de la ligne", "Travaux de nuit.", 6, 22, 5, 2, False),
]


def save_with_dates(model, objects, field="created_at"):
    """Enregistre en gardant la date, que auto_now_add remplacerait par l'heure actuelle."""
    dates = [getattr(obj, field) for obj in objects]
    model.objects.bulk_create(objects)
    for obj, date in zip(objects, dates, strict=True):
        setattr(obj, field, date)
    model.objects.bulk_update(objects, [field])


class Command(BaseCommand):
    help = "Crée des comptes, incidents, coupures programmées et notifications de démo."

    def add_arguments(self, parser):
        parser.add_argument("--password", help=f"mot de passe des comptes de démo (en local : {DEFAULT_PASSWORD})")

    @transaction.atomic
    def handle(self, *args, **options):
        password = options["password"]
        if not password:
            # Un compte admin au mot de passe connu de tous ne doit pas arriver sur un vrai serveur.
            if not settings.DEBUG:
                raise CommandError("Hors du mode DEBUG, choisissez un mot de passe avec --password.")
            password = DEFAULT_PASSWORD

        if not Neighborhood.objects.exists():
            call_command("load_neighborhoods", stdout=self.stdout)

        self.now = timezone.now()
        self.random = random.Random(16)  # tirage fixe : la démo est la même à chaque lancement
        self.clear()
        self.create_users(password)
        self.areas = self.find_areas()
        self.incidents, self.reports, self.confirmations, self.events = [], [], [], []

        for kind in OutageType:
            for status in ACTIVE:
                self.add_incident(kind, status)
        self.add_incident(OutageType.POWER, S.REPORTED, self.suspect)  # à rejeter pendant la démo
        for _ in range(RESOLVED):
            self.add_incident(self.random_kind(), S.RESOLVED)
        for author, count in self.fakes.items():
            for _ in range(count):
                self.add_incident(self.random_kind(), S.REJECTED, author)

        Incident.objects.bulk_create(self.incidents)
        save_with_dates(Report, self.reports)
        save_with_dates(Confirmation, self.confirmations)
        save_with_dates(IncidentEvent, self.events)
        self.create_scheduled_outages()
        self.create_subscriptions()
        self.create_notifications()

        self.stdout.write(
            self.style.SUCCESS(
                f"{len(DEMO_PHONES)} comptes, {len(self.reports)} signalements et {len(self.incidents)} incidents "
                f"de démo ({2 * len(ACTIVE) + 1} en cours)."
            )
        )
        self.stdout.write(
            f"{len(self.outages)} coupures programmées, {len(self.subscriptions)} abonnements "
            f"et {len(self.notifications)} notifications."
        )
        for phone, name, _, _ in STAFF:
            self.stdout.write(f"  {phone}  {name}")
        self.stdout.write(f"  +{FIRST_CITIZEN}  premier des {CITIZENS} citoyens, abonné à 3 quartiers")
        self.stdout.write(f"  {self.suspect.phone}  citoyen suspect ; {self.blocked.phone}  citoyen bloqué")
        if not options["password"]:
            self.stdout.write(f"  Mot de passe : {password}")

    def clear(self):
        demo_reports = Report.objects.filter(user__phone__in=DEMO_PHONES)
        others = Report.objects.exclude(user__phone__in=DEMO_PHONES).filter(incident__isnull=False)
        Incident.objects.filter(pk__in=demo_reports.values("incident")).exclude(
            pk__in=others.values("incident")
        ).delete()
        # Supprimer un incident détache ses signalements : ils sont maintenant sans incident.
        demo_reports.filter(incident__isnull=True).delete()
        ScheduledOutage.objects.filter(created_by__phone__in=DEMO_PHONES).delete()
        Subscription.objects.filter(user__phone__in=DEMO_PHONES).delete()
        Notification.objects.filter(user__phone__in=DEMO_PHONES).delete()

    def create_users(self, password):
        hashed = make_password(password)  # une seule fois : le hachage est volontairement lent
        rows = list(STAFF)
        names = [f"{first} Ould {family}" for first in MEN for family in FAMILIES if first != family]
        names += [f"{first} Mint {family}" for first in WOMEN for family in FAMILIES]
        for index, name in enumerate(self.random.sample(names, CITIZENS)):
            rows.append((f"+{FIRST_CITIZEN + index}", name, User.Role.CITIZEN, None))

        users = []
        for phone, name, role, operator in rows:
            is_admin = role == User.Role.ADMIN
            fields = {
                "full_name": name,
                "role": role,
                "operator": operator,
                "language": self.random.choice(["ar", "ar", "fr"]) if role == User.Role.CITIZEN else "fr",
                "password": hashed,
                "reliability": 1,
                "is_blocked": False,
                "blocked_reason": None,
                "is_active": True,
                "is_staff": is_admin,
                "is_superuser": is_admin,
            }
            users.append(User.objects.update_or_create(phone=phone, defaults=fields)[0])
        User.objects.filter(phone__in=DEMO_PHONES).update(created_at=self.now - timedelta(days=HISTORY_DAYS + 10))

        *self.citizens, self.suspect, self.blocked = users[len(STAFF) :]
        self.fakes = {self.suspect: FAKES_OF_SUSPECT, self.blocked: FAKES_OF_BLOCKED}
        for user, count in self.fakes.items():
            user.reliability = max(Decimal(0), 1 - count * Decimal(str(settings.REPORT_REJECTION_PENALTY)))
        self.blocked.is_blocked = True
        self.blocked.blocked_reason = "Faux signalements répétés"
        User.objects.bulk_update(self.fakes, ["reliability", "is_blocked", "blocked_reason"])

        self.moderator = users[1]
        self.agents = {user.operator: user for user in users[2:4]}

    def find_areas(self):
        """Associe à chaque quartier ses lieux habités, ou son centre s'il n'en a pas."""
        areas = []
        for neighborhood in Neighborhood.objects.all():
            points = [Point(lng, lat, srid=4326) for lng, lat in PLACES]
            places = [point for point in points if neighborhood.area.covers(point)]
            areas.append((neighborhood, places or [neighborhood.center]))
        return areas

    def near(self, point, meters):
        spread = meters * DEGREES_PER_METER
        return Point(point.x + self.random.gauss(0, spread), point.y + self.random.gauss(0, spread), srid=4326)

    def choose_places(self, kind, started_at, count):
        """Quartier, centre et position des signalements, à l'écart des coupures du même moment."""
        for _ in range(1000):
            # Chaque quartier passe à son tour, pour que la carte soit remplie partout.
            neighborhood, places = self.areas[len(self.incidents) % len(self.areas)]
            origin = self.near(self.random.choice(places), 450)
            spots = [self.near(origin, 110) for _ in range(count)]
            center = MultiPoint(spots, srid=4326).centroid
            inside = all(neighborhood.area.covers(point) for point in [center, *spots])
            # Moins de 500 m et moins de 2 h : ce serait la même coupure (règle de regroupement).
            too_close = any(
                other.type == kind
                and abs(other.started_at - started_at) < timedelta(hours=4)
                and other.center.distance(center) < 1000 * DEGREES_PER_METER
                for other in self.incidents
            )
            grouped = all(center.distance(spot) < 450 * DEGREES_PER_METER for spot in spots)
            if inside and grouped and not too_close:
                return neighborhood, center, spots
        raise CommandError("Impossible de placer un incident de démo dans les quartiers.")

    def choose_period(self, kind, status):
        if status in (S.REPORTED, S.CONFIRMED, S.IN_PROGRESS):
            minutes = {S.REPORTED: (8, 40), S.CONFIRMED: (45, 150), S.IN_PROGRESS: (90, 300)}[status]
            return self.now - timedelta(minutes=self.random.randint(*minutes)), self.now
        duration = MEDIAN_MINUTES[kind] * self.random.lognormvariate(0, 0.5)
        duration = timedelta(minutes=min(max(duration, 30), 16 * 60))
        day = timezone.localtime(self.now) - timedelta(days=self.random.randint(1, HISTORY_DAYS))
        hour = self.random.choices(range(24), HOURS[kind])[0]
        start = day.replace(hour=hour, minute=self.random.randint(0, 59), second=0, microsecond=0)
        end = start + duration
        # Une coupure d'hier peut se terminer dans le futur : on la recule d'un jour.
        return (start, end) if end < self.now else (start - timedelta(days=1), end - timedelta(days=1))

    def random_kind(self):
        return OutageType.POWER if self.random.random() < 0.65 else OutageType.WATER

    def add_incident(self, kind, status, author=None):
        started_at, ended_at = self.choose_period(kind, status)
        length = ended_at - started_at
        if author:
            people = 1
        elif status == S.REPORTED:
            people = self.random.randint(1, 2)
        else:
            people = self.random.choices([3, 4, 5, 6, 7, 8, 10, 12, 14], [5, 6, 6, 5, 4, 3, 3, 2, 1])[0]
        report_count = self.random.randint(1, max(1, min(people, 6)))
        neighborhood, center, spots = self.choose_places(kind, started_at, report_count)
        participants = [author] if author else self.random.sample(self.citizens, people)
        is_fake = status == S.REJECTED

        incident = Incident(
            type=kind,
            neighborhood=neighborhood,
            center=center,
            status=status,
            severity=calculate_severity(people),
            reports_count=0 if is_fake else report_count,  # un signalement rejeté ne compte plus
            started_at=started_at,
            resolved_at=ended_at if status == S.RESOLVED else None,
        )
        self.incidents.append(incident)

        # Les signalements arrivent dans la première heure, les « Moi aussi » ensuite.
        window = min(length * 0.4, timedelta(hours=1))
        report_times = [started_at, *sorted(started_at + window * self.random.random() for _ in spots[1:])]
        for user, spot, moment in zip(participants, spots, report_times, strict=False):
            has_comment = self.random.random() < 0.6
            self.reports.append(
                Report(
                    client_id=uuid4(),
                    user=user,
                    type=kind,
                    location=spot,
                    neighborhood=neighborhood,
                    incident=incident,
                    comment=self.random.choice(COMMENTS[kind]) if has_comment else "",
                    status=Report.Status.REJECTED if is_fake else Report.Status.ATTACHED,
                    rejection_reason="Aucune coupure constatée" if is_fake else None,
                    reported_at=moment,
                    created_at=moment + timedelta(seconds=self.random.randint(1, 5)),
                )
            )
        votes = people - report_count
        vote_times = sorted(started_at + length * self.random.uniform(0.05, 0.55) for _ in range(votes))
        for user, moment in zip(participants[report_count:], vote_times, strict=True):
            self.add_confirmation(incident, user, Confirmation.Kind.STILL_OUT, moment)

        if status == S.REPORTED:
            return
        if status == S.REJECTED:
            note = "Faux signalement"
            self.add_event(incident, self.moderator, S.REPORTED, S.REJECTED, started_at + length * 0.5, note)
            return

        # Confirmé à l'arrivée de la troisième personne.
        confirmed_at = sorted(report_times + vote_times)[2] + timedelta(seconds=6)
        note = "Confirmation automatique par les citoyens."
        self.add_event(incident, None, S.REPORTED, S.CONFIRMED, confirmed_at, note)
        if status == S.CONFIRMED:
            return

        previous = S.CONFIRMED
        agent = self.agents[OPERATOR_OF[kind]]
        if status == S.IN_PROGRESS or self.random.random() < 0.7:
            taken_at = confirmed_at + (ended_at - confirmed_at) * self.random.uniform(0.1, 0.6)
            self.add_event(incident, agent, S.CONFIRMED, S.IN_PROGRESS, taken_at, "Équipe envoyée")
            incident.assigned_agent = agent
            previous = S.IN_PROGRESS
        if status == S.IN_PROGRESS:
            return

        if previous == S.IN_PROGRESS and self.random.random() < 0.6:
            self.add_event(incident, agent, previous, S.RESOLVED, ended_at, "Service rétabli")
        else:
            # Trois « C'est revenu », le dernier ferme l'incident.
            for user, moment in zip(participants, (0.93, 0.97, 1), strict=False):
                self.add_confirmation(incident, user, Confirmation.Kind.RESTORED, started_at + length * moment)
            note = "Rétablissement confirmé par les citoyens."
            self.add_event(incident, None, previous, S.RESOLVED, ended_at, note)

    def add_confirmation(self, incident, user, kind, moment):
        self.confirmations.append(Confirmation(incident=incident, user=user, kind=kind, created_at=moment))

    def add_event(self, incident, actor, from_status, to_status, moment, note):
        self.events.append(
            IncidentEvent(
                incident=incident,
                actor=actor,
                from_status=from_status,
                to_status=to_status,
                note=note,
                created_at=moment,
            )
        )

    def create_scheduled_outages(self):
        """Coupures passées, en cours, à venir et annulée. `published_at` sert seulement aux notifications."""
        self.outages = []
        neighborhoods = [neighborhood for neighborhood, _ in self.areas]
        today = timezone.localtime(self.now).replace(hour=0, minute=0, second=0, microsecond=0)

        # En cours : elle explique la première coupure d'électricité confirmée de la carte.
        cause = next(i for i in self.incidents if i.type == OutageType.POWER and i.status == S.CONFIRMED)
        start = cause.started_at.replace(minute=0, second=0, microsecond=0)
        end = self.now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=3)
        self.add_outage(cause.type, "Travaux sur le réseau", "", start, end, [cause.neighborhood])

        for kind, title, description, day, hour, length, count, is_cancelled in SCHEDULED:
            start = today + timedelta(days=day, hours=hour)
            places = self.random.sample(neighborhoods, count)
            self.add_outage(kind, title, description, start, start + timedelta(hours=length), places, is_cancelled)

    def add_outage(self, kind, title, description, start, end, neighborhoods, is_cancelled=False):
        operator = OPERATOR_OF[kind]
        outage = ScheduledOutage.objects.create(
            operator=operator,
            type=kind,
            title=title,
            description=description,
            start_at=start,
            end_at=end,
            created_by=self.agents[operator],
            is_cancelled=is_cancelled,
        )
        outage.neighborhoods.set(neighborhoods)
        outage.published_at = min(start - timedelta(days=3), self.now - timedelta(hours=20))
        self.outages.append(outage)
        if not is_cancelled:
            # Même règle que le regroupement des vrais signalements
            Incident.objects.filter(
                pk__in=[incident.pk for incident in self.incidents],
                type=kind,
                neighborhood__in=neighborhoods,
                started_at__range=(start, end),
            ).update(scheduled_outage=outage)

    def create_subscriptions(self):
        """Le premier citoyen suit 3 quartiers, dont celui de la coupure programmée en cours."""
        neighborhoods = [neighborhood for neighborhood, _ in self.areas]
        first = self.outages[0].neighborhoods.get()
        others = [neighborhood for neighborhood in neighborhoods if neighborhood != first]
        choices = [(self.citizens[0], [first, *self.random.sample(others, 2)], Subscription.Types.BOTH)]
        for user in self.citizens[1:26]:
            places = self.random.sample(neighborhoods, self.random.randint(1, 2))
            choices.append((user, places, self.random.choice(Subscription.Types.values)))
        self.subscriptions = Subscription.objects.bulk_create(
            Subscription(user=user, neighborhood=neighborhood, types=types)
            for user, places, types in choices
            for neighborhood in places
        )

    def create_notifications(self):
        """Celles des derniers jours, avec les vrais textes. Rien n'est envoyé aux téléphones."""
        kinds = Notification.Kind
        self.notifications = []
        for event in self.events:
            if event.to_status in KIND_BY_STATUS:
                self.notify(KIND_BY_STATUS[event.to_status], event.created_at, incident=event.incident)
        for outage in self.outages:
            self.notify(kinds.SCHEDULED_PUBLISHED, outage.published_at, scheduled_outage=outage)
            if outage.is_cancelled:
                self.notify(kinds.SCHEDULED_CANCELLED, self.now - timedelta(hours=2), scheduled_outage=outage)
        save_with_dates(Notification, self.notifications, "sent_at")

    def notify(self, kind, moment, incident=None, scheduled_outage=None):
        if moment < self.now - timedelta(days=NOTIFIED_DAYS):
            return
        source = incident or scheduled_outage
        context = incident_context(incident) if incident else outage_context(scheduled_outage)
        if kind == Notification.Kind.INCIDENT_CONFIRMED:
            context["people"] = 3  # envoyée dès la troisième personne

        subscriptions = find_subscriptions(kind, source).select_related("user", "neighborhood")
        for subscription in subscriptions.order_by("user_id", "id").distinct("user_id"):
            title, body = build_message(kind, subscription.user.language, subscription.neighborhood, context)
            is_old = moment < self.now - timedelta(days=1)
            self.notifications.append(
                Notification(
                    user=subscription.user,
                    kind=kind,
                    incident=incident,
                    scheduled_outage=scheduled_outage,
                    title=title,
                    body=body,
                    sent_at=moment,
                    read_at=moment + timedelta(minutes=self.random.randint(1, 600)) if is_old else None,
                )
            )
