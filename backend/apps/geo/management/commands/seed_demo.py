"""Remplit la base avec des données de démo réalistes.

python manage.py seed_demo
python manage.py seed_demo --password "un-mot-de-passe"   (obligatoire si DJANGO_DEBUG=0)

Les dates sont calculées par rapport à maintenant : relancez la commande avant une démo pour avoir
des coupures récentes. Elle remplace alors les données des comptes de démo, et ne touche ni aux
autres comptes ni aux incidents auxquels ils ont participé par un signalement.
"""

import random
from datetime import timedelta
from uuid import uuid4

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.contrib.gis.geos import MultiPoint, Point
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.geo.models import Neighborhood
from apps.incidents.incident_views import calculate_severity
from apps.incidents.models import Confirmation, Incident, IncidentEvent, Operator, OutageType, Report

DEFAULT_PASSWORD = "demo12345"
CITIZENS = 40
HISTORY_DAYS = 30
RESOLVED, REJECTED = 70, 5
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


def save_with_dates(model, objects):
    """Enregistre en gardant `created_at`, que auto_now_add remplacerait par l'heure actuelle."""
    dates = [obj.created_at for obj in objects]
    model.objects.bulk_create(objects)
    for obj, date in zip(objects, dates, strict=True):
        obj.created_at = date
    model.objects.bulk_update(objects, ["created_at"])


class Command(BaseCommand):
    help = "Crée des utilisateurs, signalements et incidents de démo répartis sur les quartiers."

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
        for index in range(RESOLVED + REJECTED):
            kind = OutageType.POWER if self.random.random() < 0.65 else OutageType.WATER
            self.add_incident(kind, S.RESOLVED if index < RESOLVED else S.REJECTED)

        Incident.objects.bulk_create(self.incidents)
        save_with_dates(Report, self.reports)
        save_with_dates(Confirmation, self.confirmations)
        save_with_dates(IncidentEvent, self.events)

        self.stdout.write(
            self.style.SUCCESS(
                f"{len(DEMO_PHONES)} comptes, {len(self.reports)} signalements et {len(self.incidents)} incidents "
                f"de démo ({2 * len(ACTIVE)} en cours)."
            )
        )
        for phone, name, _, _ in STAFF:
            self.stdout.write(f"  {phone}  {name}")
        self.stdout.write(f"  +{FIRST_CITIZEN}  premier des {CITIZENS} citoyens")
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

        self.citizens = users[len(STAFF) :]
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

    def add_incident(self, kind, status):
        started_at, ended_at = self.choose_period(kind, status)
        length = ended_at - started_at
        if status in (S.REPORTED, S.REJECTED):
            people = self.random.randint(1, 2)
        else:
            people = self.random.choices([3, 4, 5, 6, 7, 8, 10, 12, 14], [5, 6, 6, 5, 4, 3, 3, 2, 1])[0]
        report_count = self.random.randint(1, max(1, min(people, 6)))
        neighborhood, center, spots = self.choose_places(kind, started_at, report_count)
        participants = self.random.sample(self.citizens, people)

        incident = Incident(
            type=kind,
            neighborhood=neighborhood,
            center=center,
            status=status,
            severity=calculate_severity(people),
            reports_count=report_count,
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
                    status=Report.Status.ATTACHED,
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
