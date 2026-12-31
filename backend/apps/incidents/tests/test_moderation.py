from decimal import Decimal
from uuid import uuid4

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.geo.models import Neighborhood
from apps.incidents.models import Incident, Report

pytestmark = pytest.mark.django_db

URL = "/api/v1/moderation/reports/"


# Création des données de test
@pytest.fixture
def neighborhood():
    polygon = Polygon.from_bbox((-16.0, 18.0, -15.9, 18.2))

    return Neighborhood.objects.create(
        name_fr="Tevragh Zeina",
        name_ar="تفرغ زينة",
        moughataa="Tevragh Zeina",
        city="Nouakchott",
        area=MultiPolygon(polygon, srid=4326),
        center=Point(-15.95, 18.1, srid=4326),
    )


@pytest.fixture
def citizen():
    return User.objects.create_user(
        phone="27000001",
        full_name="Citoyen Test",
        role=User.Role.CITIZEN,
        reliability=Decimal("1.00"),
    )


@pytest.fixture
def moderator():
    return User.objects.create_user(
        phone="27000002",
        full_name="Modérateur Test",
        role=User.Role.MODERATOR,
    )


@pytest.fixture
def admin():
    return User.objects.create_user(
        phone="27000003",
        full_name="Administrateur Test",
        role=User.Role.ADMIN,
    )


@pytest.fixture
def agent():
    return User.objects.create_user(
        phone="27000004",
        full_name="Agent Test",
        role=User.Role.AGENT,
        operator=User.Operator.SOMELEC,
    )


@pytest.fixture
def report(citizen, neighborhood):
    return Report.objects.create(
        client_id=uuid4(),
        user=citizen,
        type="power",
        location=neighborhood.center,
        neighborhood=neighborhood,
        comment="Coupure électrique",
        status=Report.Status.PENDING,
        reported_at=timezone.now(),
    )


@pytest.fixture
def incident(neighborhood):
    return Incident.objects.create(
        type="power",
        neighborhood=neighborhood,
        center=neighborhood.center,
        status=Incident.Status.REPORTED,
        reports_count=1,
        started_at=timezone.now(),
    )


def authenticated_client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def reject_url(report):
    return f"{URL}{report.pk}/reject/"


def block_url(user):
    return f"/api/v1/moderation/users/{user.pk}/block/"


def reject_report(user, report, reason="Faux signalement"):
    return authenticated_client(user).post(
        reject_url(report),
        {"reason": reason},
        format="json",
    )


def block_user(user, target, reason="Abus répétés"):
    return authenticated_client(user).post(
        block_url(target),
        {"reason": reason},
        format="json",
    )


# ROUTE 33 - LISTE DES SIGNALEMENTS


def test_moderator_list(moderator, report):
    response = authenticated_client(moderator).get(URL)

    assert response.status_code == 200, response.data
    assert response.data["count"] == 1
    assert response.data["results"][0]["id"] == report.pk


def test_admin_list(admin, report):
    response = authenticated_client(admin).get(URL)

    assert response.status_code == 200
    assert response.data["count"] == 1


def test_empty_list(moderator):
    response = authenticated_client(moderator).get(URL)

    assert response.status_code == 200
    assert response.data["count"] == 0
    assert response.data["results"] == []


def test_list_without_auth():
    response = APIClient().get(URL)

    assert response.status_code == 401


def test_citizen_cannot_list(citizen):
    response = authenticated_client(citizen).get(URL)

    assert response.status_code == 403


def test_agent_cannot_list(agent):
    response = authenticated_client(agent).get(URL)

    assert response.status_code == 403


def test_blocked_moderator(moderator):
    moderator.is_blocked = True
    moderator.save()

    response = authenticated_client(moderator).get(URL)

    assert response.status_code == 403
    assert response.data["error"]["code"] == "account_blocked"


def test_filter_pending(moderator, report):
    response = authenticated_client(moderator).get(
        URL,
        {"status": "pending"},
    )

    assert response.status_code == 200
    assert response.data["count"] == 1


def test_filter_rejected(moderator, report):
    response = authenticated_client(moderator).get(
        URL,
        {"status": "rejected"},
    )

    assert response.status_code == 200
    assert response.data["count"] == 0


def test_invalid_status_filter(moderator):
    response = authenticated_client(moderator).get(
        URL,
        {"status": "unknown"},
    )

    assert response.status_code == 400


def test_suspect_author(moderator, report, citizen):
    citizen.reliability = Decimal("0.40")
    citizen.save()

    response = authenticated_client(moderator).get(
        URL,
        {"suspect": "true"},
    )

    assert response.status_code == 200
    assert response.data["count"] == 1


def test_reliable_author(moderator, report):
    response = authenticated_client(moderator).get(
        URL,
        {"suspect": "true"},
    )

    assert response.status_code == 200
    assert response.data["count"] == 0


def test_suspect_threshold(moderator, report, citizen):
    citizen.reliability = Decimal("0.50")
    citizen.save()

    response = authenticated_client(moderator).get(
        URL,
        {"suspect": "true"},
    )

    assert response.status_code == 200
    assert response.data["count"] == 0


def test_non_suspect_filter(moderator, report):
    response = authenticated_client(moderator).get(
        URL,
        {"suspect": "false"},
    )

    assert response.status_code == 200
    assert response.data["count"] == 1


def test_invalid_suspect_filter(moderator):
    response = authenticated_client(moderator).get(
        URL,
        {"suspect": "incorrect"},
    )

    assert response.status_code == 400


# Vérification du contrat API v1.1.1
def test_author_format(moderator, report, citizen):
    response = authenticated_client(moderator).get(URL)

    assert response.status_code == 200

    author = response.data["results"][0]["author"]

    assert set(author) == {
        "id",
        "full_name",
        "reliability",
        "is_blocked",
    }

    assert author["id"] == citizen.pk
    assert author["full_name"] == citizen.full_name
    assert author["reliability"] == 1.0
    assert author["is_blocked"] is False
    assert "phone" not in author
    assert "password" not in author


def test_pagination(moderator, report):
    response = authenticated_client(moderator).get(
        URL,
        {"page": 1, "page_size": 10},
    )

    assert response.status_code == 200

    assert set(response.data) == {
        "count",
        "next",
        "previous",
        "results",
    }


# ROUTE 34 - REJET D'UN SIGNALEMENT


def test_moderator_reject(moderator, report):
    response = reject_report(moderator, report)

    assert response.status_code == 200, response.data

    report.refresh_from_db()

    assert report.status == Report.Status.REJECTED
    assert report.rejection_reason == "Faux signalement"


def test_admin_reject(admin, report):
    response = reject_report(admin, report)

    assert response.status_code == 200

    report.refresh_from_db()

    assert report.status == Report.Status.REJECTED


def test_reliability_decreases(moderator, report, citizen):
    response = reject_report(moderator, report)

    assert response.status_code == 200

    citizen.refresh_from_db()

    assert citizen.reliability == Decimal("0.90")
    assert response.data["author"]["reliability"] == 0.9
    assert "phone" not in response.data["author"]


def test_reliability_never_negative(moderator, report, citizen):
    citizen.reliability = Decimal("0.05")
    citizen.save()

    response = reject_report(moderator, report)

    assert response.status_code == 200

    citizen.refresh_from_db()

    assert citizen.reliability == Decimal("0.00")


def test_configurable_penalty(
    moderator,
    report,
    citizen,
    settings,
):
    settings.REPORT_REJECTION_PENALTY = "0.20"

    response = reject_report(moderator, report)

    assert response.status_code == 200

    citizen.refresh_from_db()

    assert citizen.reliability == Decimal("0.80")


def test_duplicate_rejection(moderator, report, citizen):
    first = reject_report(moderator, report)
    second = reject_report(moderator, report)

    assert first.status_code == 200
    assert second.status_code == 409

    citizen.refresh_from_db()

    assert citizen.reliability == Decimal("0.90")


def test_reject_without_auth(report):
    response = APIClient().post(
        reject_url(report),
        {"reason": "Faux signalement"},
        format="json",
    )

    assert response.status_code == 401


def test_citizen_cannot_reject(citizen, report):
    response = reject_report(citizen, report)

    assert response.status_code == 403

    report.refresh_from_db()

    assert report.status == Report.Status.PENDING


def test_agent_cannot_reject(agent, report):
    response = reject_report(agent, report)

    assert response.status_code == 403


def test_reject_missing_reason(moderator, report):
    response = authenticated_client(moderator).post(
        reject_url(report),
        {},
        format="json",
    )

    assert response.status_code == 400


@pytest.mark.parametrize("reason", ["", "   ", "a" * 281, None])
def test_invalid_rejection_reason(
    moderator,
    report,
    citizen,
    reason,
):
    response = reject_report(moderator, report, reason)

    assert response.status_code == 400

    report.refresh_from_db()
    citizen.refresh_from_db()

    assert report.status == Report.Status.PENDING
    assert citizen.reliability == Decimal("1.00")


def test_reject_not_found(moderator):
    response = authenticated_client(moderator).post(
        f"{URL}999999/reject/",
        {"reason": "Faux signalement"},
        format="json",
    )

    assert response.status_code == 404


def test_reject_attached_report(moderator, report, incident):
    report.incident = incident
    report.status = Report.Status.ATTACHED
    report.save()

    response = reject_report(moderator, report)

    assert response.status_code == 200, response.data

    incident.refresh_from_db()
    report.refresh_from_db()

    assert incident.reports_count == 0
    assert report.status == Report.Status.REJECTED


def test_reject_one_of_two_reports(
    moderator,
    report,
    incident,
    citizen,
    neighborhood,
):
    report.incident = incident
    report.status = Report.Status.ATTACHED
    report.save()

    Report.objects.create(
        client_id=uuid4(),
        user=citizen,
        type="power",
        location=neighborhood.center,
        neighborhood=neighborhood,
        incident=incident,
        status=Report.Status.ATTACHED,
        reported_at=timezone.now(),
    )

    incident.reports_count = 2
    incident.save()

    response = reject_report(moderator, report)

    assert response.status_code == 200, response.data

    incident.refresh_from_db()

    assert incident.reports_count == 1


# ROUTE 35 - BLOCAGE D'UN UTILISATEUR


def test_moderator_block(moderator, citizen):
    response = block_user(moderator, citizen)

    assert response.status_code == 200, response.data

    citizen.refresh_from_db()

    assert citizen.is_blocked is True
    assert citizen.blocked_reason == "Abus répétés"


def test_admin_block(admin, citizen):
    response = block_user(admin, citizen)

    assert response.status_code == 200

    citizen.refresh_from_db()

    assert citizen.is_blocked is True


def test_block_response_format(moderator, citizen):
    response = block_user(moderator, citizen)

    assert response.status_code == 200

    assert set(response.data) == {
        "id",
        "full_name",
        "reliability",
        "is_blocked",
        "blocked_reason",
    }

    assert response.data["is_blocked"] is True
    assert response.data["blocked_reason"] == "Abus répétés"
    assert "phone" not in response.data
    assert "password" not in response.data


def test_block_without_auth(citizen):
    response = APIClient().post(
        block_url(citizen),
        {"reason": "Abus"},
        format="json",
    )

    assert response.status_code == 401


def test_citizen_cannot_block(citizen, agent):
    response = block_user(citizen, agent)

    assert response.status_code == 403

    agent.refresh_from_db()

    assert agent.is_blocked is False


def test_agent_cannot_block(agent, citizen):
    response = block_user(agent, citizen)

    assert response.status_code == 403


def test_cannot_block_self(moderator):
    response = block_user(moderator, moderator)

    assert response.status_code == 403


def test_cannot_block_admin(moderator, admin):
    response = block_user(moderator, admin)

    assert response.status_code == 403

    admin.refresh_from_db()

    assert admin.is_blocked is False


def test_block_missing_reason(moderator, citizen):
    response = authenticated_client(moderator).post(
        block_url(citizen),
        {},
        format="json",
    )

    assert response.status_code == 400


@pytest.mark.parametrize("reason", ["", "   ", "a" * 281, None])
def test_invalid_block_reason(moderator, citizen, reason):
    response = block_user(moderator, citizen, reason)

    assert response.status_code == 400

    citizen.refresh_from_db()

    assert citizen.is_blocked is False


def test_block_not_found(moderator):
    response = authenticated_client(moderator).post(
        "/api/v1/moderation/users/999999/block/",
        {"reason": "Abus"},
        format="json",
    )

    assert response.status_code == 404


def test_block_twice(moderator, citizen):
    first = block_user(moderator, citizen, "Premier motif")
    second = block_user(moderator, citizen, "Deuxième motif")

    assert first.status_code == 200
    assert second.status_code == 200

    citizen.refresh_from_db()

    assert citizen.is_blocked is True
    assert citizen.blocked_reason == "Premier motif"


# Vérifier que le compte bloqué ne peut plus utiliser les routes protégées
def test_blocked_user_access(moderator, citizen):
    response = block_user(moderator, citizen)

    assert response.status_code == 200

    citizen.refresh_from_db()

    response = authenticated_client(citizen).get("/api/v1/reports/mine/")

    assert response.status_code == 403
    assert response.data["error"]["code"] == "account_blocked"


# Vérifier que les anciennes routes restent confidentielles
def test_report_detail_without_author(moderator, report):
    response = authenticated_client(moderator).get(f"/api/v1/reports/{report.pk}/")

    assert response.status_code == 200
    assert "author" not in response.data


def test_my_reports_without_author(citizen, report):
    response = authenticated_client(citizen).get("/api/v1/reports/mine/")

    assert response.status_code == 200
    assert "author" not in response.data["results"][0]
