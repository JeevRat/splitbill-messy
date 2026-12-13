import os

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.routes_expenses import _check_expense


def test_stores_an_expense(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    created = client.post("/groups", json={"name": "Trip", "participants": ["Asha", "Dev"]})
    group_id = created.json()["id"]
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "50.00", "description": "cab"},
    )
    assert response.status_code == 201
    assert response.json()["payer"] == "Asha"


@pytest.mark.parametrize(
    "amount",
    [
        "not-money", "NaN", "Infinity", -1, 0, None, True, "0.00", "0.0049", "0.005",
        "0.0051", "10.999", "10.9", "10", "-10.00", 10.99,
    ],
)
def test_rejects_invalid_expense_amounts(tmp_path, monkeypatch, amount):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    created = client.post("/groups", json={"name": "Trip", "participants": ["Asha", "Dev"]})
    group_id = created.json()["id"]
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": amount, "description": "cab"},
    )
    assert response.status_code in {400, 422}


def test_rejects_unknown_payer_and_missing_group(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    created = client.post("/groups", json={"name": "Trip", "participants": ["Asha", "Dev"]})
    group_id = created.json()["id"]
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Mira", "amount": "10.00", "description": "cab"},
    )
    assert response.status_code in {400, 422}
    assert client.get("/groups/99999/settlement").status_code == 404
    assert client.post(
        "/groups/99999/expenses",
        json={"payer": "Asha", "amount": "10.00", "description": "cab"},
    ).status_code == 404
    assert client.get("/groups/99999/summary").status_code == 404


def test_accepts_exactly_one_paisa(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    created = client.post("/groups", json={"name": "Trip", "participants": ["Asha", "Dev"]})
    group_id = created.json()["id"]
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "0.01", "description": "snack"},
    )
    assert response.status_code == 201
    assert response.json()["amount"] == "0.01"


@pytest.mark.parametrize(
    "overrides",
    [
        {"payer": None},
        {"payer": "  "},
        {"description": 2},
        {"participants": "Asha"},
        {"participants": []},
        {"participants": [None]},
        {"participants": ["  "]},
        {"participants": ["Mira"]},
        {"participants": ["Asha", "Asha"]},
    ],
)
def test_rejects_invalid_expense_fields(tmp_path, monkeypatch, overrides):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    created = client.post("/groups", json={"name": "Trip", "participants": ["Asha", "Dev"]})
    group_id = created.json()["id"]
    payload = {"payer": "Asha", "amount": "10.00", "description": "cab"}
    payload.update(overrides)
    response = client.post(f"/groups/{group_id}/expenses", json=payload)
    assert response.status_code in {400, 422}


def test_expense_validation_rejects_a_non_object_body():
    with pytest.raises(ValueError, match="body"):
        _check_expense([], ["Asha"])


def test_summary_endpoint_formats_empty_and_nonempty_settlements(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    monkeypatch.setenv("CURRENCY", "INR")
    client = TestClient(create_app())
    created = client.post("/groups", json={"name": "Trip", "participants": ["Asha", "Dev"]})
    group_id = created.json()["id"]
    assert client.get(f"/groups/{group_id}/summary").json() == {
        "summary": "Trip is settled"
    }

    expense = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "10.00", "description": "cab"},
    )
    assert expense.status_code == 201
    assert client.get(f"/groups/{group_id}/summary").json() == {
        "summary": "Trip | Dev pays Asha INR 5.00"
    }
