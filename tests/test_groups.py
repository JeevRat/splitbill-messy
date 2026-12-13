import os

import pytest
from fastapi.testclient import TestClient

from app.db import get_group, insert_expense, list_expenses
from app.main import create_app
from app.routes_groups import _require_group_body


def test_creates_a_group(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    response = client.post(
        "/groups",
        json={"name": "Friday dinner", "participants": ["Dev", "Rhea", "Asha"]},
    )
    assert response.status_code == 201
    assert response.json()["name"] == "Friday dinner"


def test_preserves_apostrophe_in_ordinary_name(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    response = client.post(
        "/groups",
        json={"name": "O'Brien dinner", "participants": ["O'Brien", "Dev"]},
    )
    assert response.status_code == 201
    assert response.json()["participants"] == ["O'Brien", "Dev"]
    assert get_group(response.json()["id"])["participants"] == ["O'Brien", "Dev"]


def test_rejects_blank_group_or_participant_names(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())

    blank_name = client.post(
        "/groups",
        json={"name": "   ", "participants": ["Dev"]},
    )
    blank_participant = client.post(
        "/groups",
        json={"name": "Dinner", "participants": [""]},
    )

    assert blank_name.status_code in (400, 422)
    assert blank_participant.status_code in (400, 422)


def test_database_expense_round_trip(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    created = client.post(
        "/groups",
        json={"name": "Trip", "participants": ["O'Brien", "Dev"]},
    )
    group_id = created.json()["id"]

    expense_id = insert_expense(
        group_id,
        "O'Brien",
        "25.00",
        "ticket",
        ["O'Brien", "Dev"],
    )

    assert get_group(group_id)["name"] == "Trip"
    assert list_expenses(group_id) == [
        {
            "id": expense_id,
            "payer": "O'Brien",
            "amount": "25.00",
            "description": "ticket",
            "participants": ["O'Brien", "Dev"],
        }
    ]


def test_public_group_lookup_and_missing_group(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    created = client.post(
        "/groups",
        json={"name": "Dinner", "participants": ["Asha", "Dev"]},
    )
    group_id = created.json()["id"]

    found = client.get(f"/groups/{group_id}")
    missing = client.get("/groups/999999")

    assert found.status_code == 200
    assert found.json() == {
        "id": group_id,
        "name": "Dinner",
        "participants": ["Asha", "Dev"],
    }
    assert missing.status_code == 404


def test_missing_and_invalid_group_fields_return_client_errors(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())

    cases = [
        {},
        {"name": "Dinner"},
        {"name": "Dinner", "participants": []},
        {"name": "Dinner", "participants": ["Asha", "Asha"]},
        {"name": "Dinner", "participants": [123]},
    ]

    for payload in cases:
        response = client.post("/groups", json=payload)
        assert response.status_code in (400, 422)
        assert response.status_code != 500


def test_group_body_helper_rejects_non_mapping():
    with pytest.raises(ValueError, match="body"):
        _require_group_body([])
