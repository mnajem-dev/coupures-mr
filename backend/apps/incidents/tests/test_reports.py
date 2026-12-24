from datetime import timedelta
from io import BytesIO
from uuid import uuid4

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from apps.accounts.models import User
from apps.geo.models import Neighborhood
from apps.incidents.models import Report
from apps.incidents.serializers import ReportCreateSerializer

REPORTS = "/api/v1/reports/"
MINE = "/api/v1/reports/mine/"


@pytest.fixture
def neighborhood(db):
    polygon = Polygon.from_bbox((-16.0, 18.0, -15.9, 18.2))

    return Neighborhood.objects.create(
        name_fr="Quartier Test",
        name_ar="حي تجريبي",
        moughataa="Test",
        city="Nouakchott",
        area=MultiPolygon(polygon, srid=4326),
        center=Point(-15.95, 18.1, srid=4326),
    )


@pytest.fixture
def report_data():
    return {
        "client_id": str(uuid4()),
        "type": "power",
        "comment": "Coupure électrique",
        "reported_at": timezone.now().isoformat(),
    }


@pytest.fixture
def citizen(db):
    return User.objects.create_user(
        phone="22000001",
        full_name="Citoyen Test",
        role=User.Role.CITIZEN,
    )


@pytest.fixture
def api_client(citizen):
    client = APIClient()
    client.force_authenticate(user=citizen)
    return client


@pytest.fixture
def saved_report(citizen, neighborhood):
    return Report.objects.create(
        client_id=uuid4(),
        user=citizen,
        type="power",
        location=neighborhood.center,
        neighborhood=neighborhood,
        comment="Coupure électrique",
        reported_at=timezone.now(),
    )


@pytest.fixture
def payload(neighborhood, report_data):
    return {**report_data, "neighborhood_id": neighborhood.pk}


# Test 1 : signalement avec quartier
def test_report_with_neighborhood(neighborhood, payload):
    serializer = ReportCreateSerializer(data=payload)

    assert serializer.is_valid(), serializer.errors
    assert serializer.validated_data["neighborhood"] == neighborhood
    assert serializer.validated_data["location"] == neighborhood.center


# Test 2 : signalement avec GPS
def test_report_with_gps(neighborhood, report_data):
    report_data["lat"] = 18.1
    report_data["lng"] = -15.95

    serializer = ReportCreateSerializer(data=report_data)

    assert serializer.is_valid(), serializer.errors
    assert serializer.validated_data["neighborhood"] == neighborhood


# Test 3 : absence de localisation
def test_report_without_location(report_data):
    serializer = ReportCreateSerializer(data=report_data)

    assert not serializer.is_valid()
    assert "non_field_errors" in serializer.errors


# Test 4 : commentaire trop long
def test_report_long_comment(report_data):
    report_data["comment"] = "a" * 281

    serializer = ReportCreateSerializer(data=report_data)

    assert not serializer.is_valid()
    assert "comment" in serializer.errors


# Test 5 : signalement trop ancien
def test_report_too_old(report_data):
    report_data["reported_at"] = (timezone.now() - timedelta(hours=13)).isoformat()

    serializer = ReportCreateSerializer(data=report_data)

    assert not serializer.is_valid()
    assert "reported_at" in serializer.errors


# Test 6 : type incorrect
def test_report_invalid_type(report_data):
    report_data["type"] = "internet"

    serializer = ReportCreateSerializer(data=report_data)

    assert not serializer.is_valid()
    assert "type" in serializer.errors


# Test 7 : créer un signalement
def test_create_report(api_client, payload, citizen):
    response = api_client.post(REPORTS, payload, format="json")

    assert response.status_code == 201, response.data
    assert Report.objects.count() == 1
    assert Report.objects.get().user == citizen


# Test 8 : empêcher les doublons
def test_duplicate_report(api_client, payload):
    first = api_client.post(REPORTS, payload, format="json")
    second = api_client.post(REPORTS, payload, format="json")

    assert first.status_code == 201
    assert second.status_code == 200
    assert first.data["report"]["id"] == second.data["report"]["id"]
    assert Report.objects.count() == 1


# Test 9 : limitation à 5 signalements par heure
def test_report_rate_limit(api_client, payload):
    for _ in range(5):
        payload["client_id"] = str(uuid4())

        response = api_client.post(REPORTS, payload, format="json")

        assert response.status_code == 201

    # Un doublon reste accepté même après 5 signalements
    duplicate = api_client.post(REPORTS, payload, format="json")
    assert duplicate.status_code == 200

    payload["client_id"] = str(uuid4())

    response = api_client.post(REPORTS, payload, format="json")

    assert response.status_code == 429
    assert response.data["error"]["code"] == "rate_limited"
    assert Report.objects.count() == 5


# Test 10 : compte bloqué
def test_blocked_user(api_client, citizen, payload):
    citizen.is_blocked = True
    citizen.save()

    response = api_client.post(REPORTS, payload, format="json")

    assert response.status_code == 403
    assert response.data["error"]["code"] == "account_blocked"
    assert Report.objects.count() == 0


# Test 11 : refuser un agent
def test_agent_cannot_create_report(api_client, citizen, payload):
    citizen.role = User.Role.AGENT
    citizen.save()

    response = api_client.post(REPORTS, payload, format="json")

    assert response.status_code == 403
    assert Report.objects.count() == 0


# Générer une image de test
def create_test_image(size=(100, 100)):
    image = Image.new("RGB", size, color="blue")
    buffer = BytesIO()
    image.save(buffer, format="BMP")

    return SimpleUploadedFile(
        "test.bmp",
        buffer.getvalue(),
        content_type="image/bmp",
    )


# Test 12 : photo valide
def test_report_with_photo(api_client, payload, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    payload["photo"] = create_test_image()

    response = api_client.post(REPORTS, payload, format="multipart")

    assert response.status_code == 201, response.data

    report = Report.objects.get()

    assert report.photo
    assert report.photo.storage.exists(report.photo.name)


# Test 13 : photo supérieure à 5 Mo
def test_report_large_photo(api_client, payload, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    payload["photo"] = create_test_image((1500, 1500))

    response = api_client.post(REPORTS, payload, format="multipart")

    assert response.status_code == 400, response.data
    assert "photo" in response.data["error"]["fields"]
    assert Report.objects.count() == 0


# Test 14 : fichier invalide
def test_report_invalid_photo(api_client, payload, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path

    payload["photo"] = SimpleUploadedFile(
        "test.txt",
        b"Ce fichier est un texte.",
        content_type="text/plain",
    )

    response = api_client.post(REPORTS, payload, format="multipart")

    assert response.status_code == 400, response.data
    assert "photo" in response.data["error"]["fields"]
    assert Report.objects.count() == 0


# Test 15 : consulter uniquement ses signalements
def test_my_reports(api_client, neighborhood, payload):
    created = api_client.post(REPORTS, payload, format="json")

    assert created.status_code == 201, created.data

    other_user = User.objects.create_user(
        phone="22000002",
        full_name="Autre citoyen",
        role=User.Role.CITIZEN,
    )

    Report.objects.create(
        client_id=uuid4(),
        user=other_user,
        type="water",
        location=neighborhood.center,
        neighborhood=neighborhood,
        reported_at=timezone.now(),
    )

    response = api_client.get(MINE)

    assert response.status_code == 200
    assert response.data["count"] == 1
    assert len(response.data["results"]) == 1

    result = response.data["results"][0]

    assert result["id"] == created.data["report"]["id"]
    assert result["type"] == "power"
    assert result["neighborhood"]["id"] == neighborhood.pk


# Test 16 : liste vide
def test_my_reports_empty(api_client):
    response = api_client.get(MINE)

    assert response.status_code == 200
    assert response.data["count"] == 0
    assert response.data["results"] == []


# Test 17 : compte bloqué
def test_my_reports_blocked(api_client, citizen):
    citizen.is_blocked = True
    citizen.save()

    response = api_client.get(MINE)

    assert response.status_code == 403
    assert response.data["error"]["code"] == "account_blocked"


# Test 18 : l'auteur consulte son signalement
def test_report_detail_owner(api_client, saved_report):
    response = api_client.get(f"{REPORTS}{saved_report.pk}/")

    assert response.status_code == 200
    assert response.data["id"] == saved_report.pk
    assert response.data["type"] == "power"
    assert response.data["comment"] == "Coupure électrique"


# Test 19 : refuser un autre citoyen
def test_report_detail_other_citizen(api_client, saved_report):
    other_user = User.objects.create_user(
        phone="22000003",
        full_name="Autre citoyen",
        role=User.Role.CITIZEN,
    )

    api_client.force_authenticate(user=other_user)

    response = api_client.get(f"{REPORTS}{saved_report.pk}/")

    assert response.status_code == 403
    assert response.data["error"]["code"] == "forbidden"


# Test 20 : accès du modérateur
def test_report_detail_moderator(api_client, saved_report):
    moderator = User.objects.create_user(
        phone="22000004",
        full_name="Moderateur Test",
        role=User.Role.MODERATOR,
    )

    api_client.force_authenticate(user=moderator)

    response = api_client.get(f"{REPORTS}{saved_report.pk}/")

    assert response.status_code == 200


# Test 21 : accès de l'administrateur
def test_report_detail_admin(api_client, saved_report):
    admin = User.objects.create_user(
        phone="22000005",
        full_name="Admin Test",
        role=User.Role.ADMIN,
    )

    api_client.force_authenticate(user=admin)

    response = api_client.get(f"{REPORTS}{saved_report.pk}/")

    assert response.status_code == 200


# Test 22 : signalement inexistant
def test_report_detail_not_found(api_client):
    response = api_client.get(f"{REPORTS}999999/")

    assert response.status_code == 404
    assert response.data["error"]["code"] == "not_found"


# Test 23 : utilisateur bloqué
def test_report_detail_blocked(api_client, citizen, saved_report):
    citizen.is_blocked = True
    citizen.save()

    response = api_client.get(f"{REPORTS}{saved_report.pk}/")

    assert response.status_code == 403
    assert response.data["error"]["code"] == "account_blocked"


# Test 24 : création avec un vrai jeton JWT
def test_create_report_with_jwt(citizen, payload):
    client = APIClient()

    token = AccessToken.for_user(citizen)

    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    response = client.post(
        REPORTS,
        payload,
        format="json",
    )

    assert response.status_code == 201, response.data
    assert Report.objects.count() == 1
    assert Report.objects.get().user == citizen


# Test 25 : refuser une création sans authentification
def test_create_report_without_auth(payload):
    client = APIClient()

    response = client.post(
        REPORTS,
        payload,
        format="json",
    )

    assert response.status_code == 401
    assert Report.objects.count() == 0


# Test 26 : refuser un jeton invalide
@pytest.mark.django_db
def test_invalid_jwt():
    client = APIClient()

    client.credentials(HTTP_AUTHORIZATION="Bearer token-invalide")

    response = client.get(MINE)

    assert response.status_code == 401
