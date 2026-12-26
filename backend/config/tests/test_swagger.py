"""La documentation Swagger est valide et ses exemples ont la forme des réponses."""

import pytest
from drf_spectacular.drainage import GENERATOR_STATS
from drf_spectacular.generators import SchemaGenerator
from drf_spectacular.validation import validate_schema

from config.swagger import ERRORS, ROUTES

every_route = pytest.mark.parametrize("route", ROUTES, ids=" ".join)


@pytest.fixture(scope="module")
def schema():
    with GENERATOR_STATS.silence():
        return SchemaGenerator().get_schema(request=None, public=True)


def operation(schema, route):
    method, path = route
    return schema["paths"][f"/api/v1{path}"][method]


def assert_same_shape(schema, node, example):
    """Mêmes champs des deux côtés, pour qu'un exemple oublié après un changement se voie."""
    if example is None:
        return
    if "$ref" in node:
        node = schema["components"]["schemas"][node["$ref"].rsplit("/", 1)[1]]
    if len(node.get("allOf", [])) == 1:
        return assert_same_shape(schema, node["allOf"][0], example)
    if node.get("type") == "array":
        for item in example:
            assert_same_shape(schema, node["items"], item)
    elif "properties" in node:
        assert set(example) == set(node["properties"])
        for name, value in example.items():
            assert_same_shape(schema, node["properties"][name], value)
    elif "enum" in node:
        assert example in node["enum"]


def test_the_schema_is_valid(schema):
    validate_schema(schema)


@every_route
def test_response_example_has_the_documented_shape(schema, route):
    success = {
        status: response for status, response in operation(schema, route)["responses"].items() if status.startswith("2")
    }
    assert success
    if "response" not in ROUTES[route]:
        assert list(success) == ["204"] and "content" not in success["204"]
        return
    for response in success.values():
        media = response["content"]["application/json"]
        assert_same_shape(schema, media["schema"], media["example"])


@every_route
def test_request_example_uses_known_fields(schema, route):
    body = operation(schema, route).get("requestBody")
    if body is None:
        assert "request" not in ROUTES[route]
        return
    media = body["content"]["application/json"]
    component = schema["components"]["schemas"][media["schema"]["$ref"].rsplit("/", 1)[1]]
    assert set(component.get("required", [])) <= set(media["example"]) <= set(component["properties"])


def test_errors_use_the_contract_codes(schema):
    responses = operation(schema, ("post", "/incidents/{id}/confirmations/"))["responses"]
    assert set(responses) == {"201", "400", "401", "403", "404", "409"}
    examples = responses["409"]["content"]["application/json"]["examples"]
    assert set(examples) == {"invalid_transition", "duplicate"}
    assert set(schema["components"]["schemas"]["Error"]["properties"]["error"]["properties"]["code"]["enum"]) == set(
        ERRORS
    )


def test_only_reports_accept_a_file(schema):
    multipart = [
        path
        for path, operations in schema["paths"].items()
        for documented in operations.values()
        if "multipart/form-data" in documented.get("requestBody", {}).get("content", {})
    ]
    assert multipart == ["/api/v1/reports/"]


def test_the_page_is_served(client):
    assert client.get("/api/docs/").status_code == 200
    assert client.get("/api/schema/").status_code == 200
