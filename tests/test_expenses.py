import os

import pytest
from fastapi.testclient import TestClient

from app.currency_utils import as_money, parse_money, round_rupees, to_float
from app.main import create_app
from app.routes_expenses import _require_expense_body
from app.settlement_engine import balances_for, settle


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


def test_settlement_uses_participant_order_and_leftover_rupees():
    expenses = [
        {
            "payer": "Asha",
            "amount": "100.00",
            "participants": ["Dev", "Rhea", "Asha"],
        }
    ]

    assert settle(expenses, ["Dev", "Rhea", "Asha"]) == [
        {"from": "Dev", "to": "Asha", "amount": "34.00"},
        {"from": "Rhea", "to": "Asha", "amount": "33.00"},
    ]


def test_payer_only_expense_creates_no_transfer(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    created = client.post(
        "/groups",
        json={"name": "Solo", "participants": ["Asha"]},
    )
    group_id = created.json()["id"]
    expense = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "payer": "Asha",
            "amount": "100.00",
            "description": "lunch",
            "participants": ["Asha"],
        },
    )
    settlement = client.get(f"/groups/{group_id}/settlement")

    assert expense.status_code == 201
    assert settlement.status_code == 200
    assert settlement.json() == {"transfers": []}


def test_omitted_participants_use_stored_group_order(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    created = client.post(
        "/groups",
        json={"name": "Dinner", "participants": ["Dev", "Rhea", "Asha"]},
    )
    group_id = created.json()["id"]
    expense = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "100.00", "description": "dinner"},
    )

    assert expense.status_code == 201
    assert expense.json()["participants"] == ["Dev", "Rhea", "Asha"]
    assert client.get(f"/groups/{group_id}/settlement").json()["transfers"] == [
        {"from": "Dev", "to": "Asha", "amount": "34.00"},
        {"from": "Rhea", "to": "Asha", "amount": "33.00"},
    ]


def test_amount_validation_rejects_invalid_formats(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    created = client.post(
        "/groups",
        json={"name": "Trip", "participants": ["Asha", "Dev"]},
    )
    group_id = created.json()["id"]

    for amount in ("100", "100.0", "100.000", "-1.00", "0.00", 100, None):
        response = client.post(
            f"/groups/{group_id}/expenses",
            json={"payer": "Asha", "amount": amount, "description": "invalid"},
        )
        assert response.status_code in (400, 422)
        assert response.status_code != 500


def test_unknown_person_is_rejected_without_500(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    created = client.post(
        "/groups",
        json={"name": "Trip", "participants": ["Asha", "Dev"]},
    )
    group_id = created.json()["id"]

    unknown_payer = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Nobody", "amount": "10.00", "description": "taxi"},
    )
    unknown_participant = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "payer": "Asha",
            "amount": "10.00",
            "description": "taxi",
            "participants": ["Nobody"],
        },
    )

    assert unknown_payer.status_code in (400, 422)
    assert unknown_participant.status_code in (400, 422)
    assert unknown_payer.status_code != 500
    assert unknown_participant.status_code != 500


def test_missing_group_returns_404_for_expense_settlement_and_summary():
    client = TestClient(create_app())

    expense = client.post(
        "/groups/999999/expenses",
        json={"payer": "Asha", "amount": "10.00", "description": "taxi"},
    )
    settlement = client.get("/groups/999999/settlement")
    summary = client.get("/groups/999999/summary")

    assert expense.status_code == 404
    assert settlement.status_code == 404
    assert summary.status_code == 404


def test_currency_helpers_and_balance_calculation():
    assert parse_money("100.00") == 10000
    assert to_float("10.25") == 10.25
    assert round_rupees("10.25") == 10.25
    assert as_money("10.25") == "10.25"
    assert as_money(10.25) == "10.25"
    assert balances_for(
        [{"payer": "Asha", "amount": "100.00", "participants": ["Dev", "Asha"]}],
        ["Dev", "Asha"],
    ) == {"Dev": -5000, "Asha": 5000}


def test_apostrophe_participant_can_pay_or_receive(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    created = client.post(
        "/groups",
        json={"name": "Dinner", "participants": ["O'Brien", "Dev"]},
    )
    group_id = created.json()["id"]
    expense = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "payer": "O'Brien",
            "amount": "25.00",
            "description": "tickets",
            "participants": ["O'Brien", "Dev"],
        },
    )
    settlement = client.get(f"/groups/{group_id}/settlement")

    assert expense.status_code == 201
    assert settlement.status_code == 200
    assert settlement.json()["transfers"] == [
        {"from": "Dev", "to": "O'Brien", "amount": "12.00"}
    ]


def test_public_summary_route_settled_and_with_transfer(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    monkeypatch.setenv("CURRENCY", "INR")
    client = TestClient(create_app())
    created = client.post(
        "/groups",
        json={"name": "Dinner", "participants": ["Asha", "Dev"]},
    )
    group_id = created.json()["id"]

    settled = client.get(f"/groups/{group_id}/summary")
    client.post(
        f"/groups/{group_id}/expenses",
        json={
            "payer": "Asha",
            "amount": "25.25",
            "description": "dinner",
            "participants": ["Asha", "Dev"],
        },
    )
    with_transfer = client.get(f"/groups/{group_id}/summary")

    assert settled.status_code == 200
    assert settled.json() == {"summary": "Dinner is settled"}
    assert with_transfer.status_code == 200
    assert with_transfer.json() == {
        "summary": "Dinner | Dev pays Asha INR 12.62"
    }


def test_paise_bearing_settlement_distributes_cents_in_order():
    expenses = [
        {
            "payer": "Asha",
            "amount": "10.25",
            "participants": ["Asha", "Dev", "Rhea"],
        }
    ]

    assert balances_for(expenses, ["Asha", "Dev", "Rhea"]) == {
        "Asha": 683,
        "Dev": -342,
        "Rhea": -341,
    }
    assert settle(expenses, ["Asha", "Dev", "Rhea"]) == [
        {"from": "Dev", "to": "Asha", "amount": "3.42"},
        {"from": "Rhea", "to": "Asha", "amount": "3.41"},
    ]


def test_expense_validation_rejects_missing_and_malformed_fields(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    created = client.post(
        "/groups",
        json={"name": "Dinner", "participants": ["Asha", "Dev"]},
    )
    group_id = created.json()["id"]

    cases = [
        {},
        {"payer": "", "amount": "10.00", "description": "x"},
        {"payer": "Asha", "amount": "10.00", "description": 123},
        {
            "payer": "Asha",
            "amount": "10.00",
            "description": "x",
            "participants": [],
        },
        {
            "payer": "Asha",
            "amount": "10.00",
            "description": "x",
            "participants": ["Asha", "Asha"],
        },
        {
            "payer": "Asha",
            "amount": "10.00",
            "description": "x",
            "participants": [123],
        },
    ]

    for payload in cases:
        response = client.post(f"/groups/{group_id}/expenses", json=payload)
        assert response.status_code in (400, 422)
        assert response.status_code != 500


def test_expense_body_helper_rejects_non_mapping():
    with pytest.raises(ValueError, match="body"):
        _require_expense_body([])
