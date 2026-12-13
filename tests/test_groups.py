import os

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.routes_groups import _require_name


def test_creates_a_group(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    response = client.post(
        "/groups",
        json={"name": "Friday dinner", "participants": ["Dev", "Rhea", "Asha"]},
    )
    assert response.status_code == 201
    assert response.json()["name"] == "Friday dinner"


def test_names_with_apostrophes_are_stored_as_given(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    created = client.post(
        "/groups",
        json={"name": "O'Brien's dinner", "participants": ["O'Brien", "Asha"]},
    )
    assert created.status_code == 201
    group_id = created.json()["id"]
    assert client.get(f"/groups/{group_id}").json() == {
        "id": group_id,
        "name": "O'Brien's dinner",
        "participants": ["O'Brien", "Asha"],
    }

    expense = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "payer": "O'Brien",
            "amount": "5.00",
            "description": "driver's meal",
            "participants": ["O'Brien"],
        },
    )
    assert expense.status_code == 201
    assert expense.json()["description"] == "driver's meal"


def test_blank_group_names_and_participants_are_rejected(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    for payload in [
        {"name": "  ", "participants": ["Asha"]},
        {"name": "Trip", "participants": ["  "]},
    ]:
        response = client.post("/groups", json=payload)
        assert response.status_code in {400, 422}


@pytest.mark.parametrize(
    "payload",
    [
        {"name": 2, "participants": ["Asha"]},
        {"name": "Trip"},
        {"name": "Trip", "participants": "Asha"},
        {"name": "Trip", "participants": []},
        {"name": "Trip", "participants": [1]},
        {"name": "Trip", "participants": ["Asha", "Asha"]},
    ],
)
def test_rejects_invalid_group_fields(tmp_path, monkeypatch, payload):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    response = client.post("/groups", json=payload)
    assert response.status_code in {400, 422}


def test_group_validation_rejects_a_non_object_body():
    with pytest.raises(ValueError, match="body"):
        _require_name([])


def test_missing_group_is_not_found(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    assert client.get("/groups/99999").status_code == 404
