import pytest
from fastapi.responses import JSONResponse

from app.config import currency_label, database_path
from app.exceptions import swallow
from app.models import expense_payload, group_payload, transfer_payload
from app.notifications import format_summary


def test_configuration_defaults_and_overrides(monkeypatch):
    monkeypatch.delenv("SPLITBILL_DB", raising=False)
    monkeypatch.delenv("DB_PATH", raising=False)
    monkeypatch.delenv("SPLITBILL_CURRENCY", raising=False)

    assert database_path() == "splitbill.db"
    assert currency_label() == "Rs"

    monkeypatch.setenv("SPLITBILL_DB", "/tmp/splitbill.db")
    monkeypatch.setenv("SPLITBILL_CURRENCY", "INR")

    assert database_path() == "/tmp/splitbill.db"
    assert currency_label() == "INR"


def test_database_path_prefers_splitbill_db(monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", "/tmp/primary.db")
    monkeypatch.setenv("DB_PATH", "/tmp/fallback.db")

    assert database_path() == "/tmp/primary.db"


def test_response_model_helpers_copy_public_shapes():
    assert group_payload(7, "Trip", ("Asha", "Dev")) == {
        "id": 7,
        "name": "Trip",
        "participants": ["Asha", "Dev"],
    }
    assert expense_payload(8, "Asha", "10.25", "cab", ("Asha", "Dev")) == {
        "id": 8,
        "payer": "Asha",
        "amount": "10.25",
        "description": "cab",
        "participants": ["Asha", "Dev"],
    }
    assert transfer_payload("Dev", "Asha", "10.25") == {
        "from": "Dev",
        "to": "Asha",
        "amount": "10.25",
    }


def test_summary_defaults_and_currency_override(monkeypatch):
    monkeypatch.delenv("CURRENCY", raising=False)
    assert format_summary("Dinner", []) == "Dinner is settled"
    assert format_summary(
        "Dinner",
        [{"from": "Dev", "to": "Asha", "amount": "34.00"}],
    ) == "Dinner | Dev pays Asha Rs 34.00"

    monkeypatch.setenv("CURRENCY", "INR")
    assert format_summary(
        "Dinner",
        [{"from": "Dev", "to": "Asha", "amount": "34.00"}],
    ) == "Dinner | Dev pays Asha INR 34.00"


def test_money_formatting_helpers_and_invalid_values(monkeypatch):
    from app.currency_utils import as_money, parse_money, round_rupees, to_float

    assert to_float("10.25") == 10.25
    assert round_rupees("10.25") == 10.25
    assert as_money("10.25") == "10.25"
    assert as_money(10.25) == "10.25"
    assert as_money(10) == "10.00"

    for value in ("10", "10.2", "-10.25", "0.00", None, 10):
        with pytest.raises(ValueError, match="amount"):
            parse_money(value)

    for value in (object(), float("nan"), float("inf")):
        with pytest.raises(ValueError, match="amount"):
            as_money(value)


def test_swallow_handles_unexpected_application_error():
    @swallow
    def controlled_failure():
        raise RuntimeError("controlled")

    response = controlled_failure()

    assert isinstance(response, JSONResponse)
    assert response.status_code == 500
