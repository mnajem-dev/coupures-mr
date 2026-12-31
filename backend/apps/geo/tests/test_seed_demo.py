"""Tests de la commande seed_demo : les données doivent respecter les règles du contrat."""

from collections import Counter
from datetime import timedelta
from itertools import combinations
from uuid import uuid4

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Device, Subscription, User
from apps.geo.management.commands.seed_demo import DEMO_PHONES, OPERATOR_OF
from apps.geo.models import Neighborhood
from apps.incidents.incident_views import ACTIVE_STATUSES, calculate_severity, count_participants
from apps.incidents.models import Confirmation, Incident, Report, ScheduledOutage
from apps.notifications.models import Notification

pytestmark = pytest.mark.django_db

PASSWORD = "mot-de-passe-de-test"
S = Incident.Status
MODELS = (User, Report, Incident, Confirmation, ScheduledOutage, Subscription, Notification)


def seed():
    call_command("seed_demo", password=PASSWORD)


def totals():
    return [model.objects.count() for model in MODELS]


def test_every_neighborhood_status_and_type_is_represented():
    seed()
    active = Incident.objects.filter(status__in=ACTIVE_STATUSES)
    assert set(active.values_list("neighborhood", flat=True)) == set(Neighborhood.objects.values_list("id", flat=True))
    assert set(active.values_list("type", "status")) == {(t, s) for t in OPERATOR_OF for s in ACTIVE_STATUSES}
    assert set(Incident.objects.values_list("status", flat=True)) == set(S.values)
    assert set(Incident.objects.values_list("severity", flat=True)) == {"low", "medium", "high"}


def test_positions_follow_the_grouping_rules():
    seed()
    incidents = list(Incident.objects.select_related("neighborhood").prefetch_related("reports"))
    for incident in incidents:
        assert incident.neighborhood.area.covers(incident.center)
        for report in incident.reports.all():
            assert report.type == incident.type
            assert report.neighborhood_id == incident.neighborhood_id
            assert incident.neighborhood.area.covers(report.location)
            assert report.location.distance(incident.center) * 111_000 < 500
            assert timedelta(0) <= report.reported_at - incident.started_at < timedelta(hours=2)
    for first, second in combinations(incidents, 2):
        if first.type == second.type and abs(first.started_at - second.started_at) < timedelta(hours=2):
            assert first.center.distance(second.center) * 111_000 > 500


def test_counters_and_history_are_consistent():
    seed()
    now = timezone.now()
    for incident in Incident.objects.prefetch_related("reports", "events__actor", "confirmations"):
        people = count_participants(incident)
        assert incident.reports_count == incident.reports.exclude(status="rejected").count()
        assert incident.severity == calculate_severity(people)
        assert (incident.resolved_at is not None) == (incident.status == S.RESOLVED)

        status, moment = S.REPORTED, incident.started_at
        for event in incident.events.all():
            assert event.from_status == status
            assert event.to_status in Incident.TRANSITIONS[status]
            assert moment <= event.created_at <= now
            if event.actor and event.actor.role == "agent":
                assert event.actor.operator == OPERATOR_OF[incident.type]
            status, moment = event.to_status, event.created_at
        assert status == incident.status
        if status in (S.CONFIRMED, S.IN_PROGRESS, S.RESOLVED):
            assert people >= 3
        if status == S.RESOLVED:
            assert moment == incident.resolved_at

        votes = Counter(vote.kind for vote in incident.confirmations.all())
        assert votes["restored"] in (0, 3)
        assert all(incident.started_at <= vote.created_at <= now for vote in incident.confirmations.all())


def client_for(phone):
    client = APIClient()
    client.force_authenticate(User.objects.get(phone=phone))
    return client


def test_scheduled_outages_cover_every_situation():
    seed()
    now = timezone.now()
    outages = ScheduledOutage.objects.filter(is_cancelled=False)
    assert outages.filter(end_at__lt=now).exists()
    assert outages.filter(start_at__gt=now).exists()
    assert ScheduledOutage.objects.filter(is_cancelled=True, start_at__gt=now).count() == 1
    assert outages.get(start_at__lte=now, end_at__gte=now).incidents.filter(status=S.CONFIRMED).exists()
    for outage in ScheduledOutage.objects.select_related("created_by"):
        assert outage.operator == OPERATOR_OF[outage.type] == outage.created_by.operator
        assert outage.neighborhoods.exists()
        for incident in outage.incidents.all():
            assert incident.type == outage.type
            assert outage.start_at <= incident.started_at <= outage.end_at
            assert outage.neighborhoods.contains(incident.neighborhood)


def test_moderator_finds_a_suspect_report_to_reject():
    seed()
    moderator = client_for("+22220000002")
    url = "/api/v1/moderation/reports/"
    suspects = moderator.get(url, {"suspect": "true", "status": "attached"}).json()["results"]
    assert [report["author"]["reliability"] for report in suspects] == [0.4]
    assert moderator.post(f"{url}{suspects[0]['id']}/reject/", {"reason": "Faux"}, format="json").status_code == 200

    for user in User.objects.filter(reliability__lt=1):
        rejected = user.reports.filter(status="rejected")
        assert round(10 * (1 - user.reliability)) == rejected.count()
        assert not rejected.filter(rejection_reason=None).exists()
    assert User.objects.get(is_blocked=True).blocked_reason


def test_first_citizen_has_subscriptions_and_notifications():
    seed()
    now = timezone.now()
    citizen = User.objects.get(phone="+22220000101")
    assert citizen.subscriptions.count() == 3
    assert citizen.reports.exists()
    kinds = set(Notification.objects.values_list("kind", flat=True))
    assert kinds == set(Notification.Kind.values)
    for unread in ("true", "false"):
        assert client_for(citizen.phone).get("/api/v1/notifications/", {"unread": unread}).json()["count"] > 0
    for notification in Notification.objects.all():
        assert notification.sent_at <= now
        assert notification.read_at is None or notification.sent_at < notification.read_at <= now
    assert not Device.objects.exists()  # de faux téléphones feraient échouer les envois à Expo


def test_demo_accounts_can_log_in():
    seed()
    for phone in ("20000001", "20000003", "20000101"):
        response = APIClient().post("/api/v1/auth/login/", {"phone": phone, "password": PASSWORD}, format="json")
        assert response.status_code == 200, response.json()


def test_running_twice_replaces_the_demo_data():
    seed()
    before = totals()
    citizen = User.objects.get(phone="+22220000101")
    User.objects.filter(pk=citizen.pk).update(is_blocked=True)
    seed()
    assert totals() == before
    citizen.refresh_from_db()
    assert not citizen.is_blocked


def test_other_accounts_keep_their_data():
    seed()
    user = User.objects.create_user("+22236123456", "secret-de-test", full_name="Vraie personne")
    shared = Incident.objects.filter(status__in=ACTIVE_STATUSES).first()
    fields = {
        "user": user,
        "type": shared.type,
        "location": shared.center,
        "neighborhood": shared.neighborhood,
        "reported_at": timezone.now(),
    }
    attached = Report.objects.create(client_id=uuid4(), incident=shared, status="attached", **fields)
    pending = Report.objects.create(client_id=uuid4(), **fields)
    seed()
    assert User.objects.filter(pk=user.pk).exists()
    assert Report.objects.filter(pk=pending.pk).exists()
    attached.refresh_from_db()
    assert attached.incident_id == shared.pk


def test_password_is_required_outside_debug(settings):
    with pytest.raises(CommandError, match="--password"):
        call_command("seed_demo")
    assert not User.objects.filter(phone__in=DEMO_PHONES).exists()
    settings.DEBUG = True
    call_command("seed_demo")
    assert User.objects.filter(phone__in=DEMO_PHONES).count() == len(DEMO_PHONES)
