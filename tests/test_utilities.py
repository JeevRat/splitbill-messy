import pytest

from app import config, currency_utils


def test_database_path_uses_default_and_environment(monkeypatch):
    monkeypatch.delenv("SPLITBILL_DB", raising=False)
    assert config.database_path() == "splitbill.db"

    monkeypatch.setenv("SPLITBILL_DB", "local.db")
    assert config.database_path() == "local.db"


def test_currency_label_uses_default_and_environment(monkeypatch):
    monkeypatch.delenv("SPLITBILL_CURRENCY", raising=False)
    assert config.currency_label() == "Rs"

    monkeypatch.setenv("SPLITBILL_CURRENCY", "₹")
    assert config.currency_label() == "₹"


def test_currency_conversion_and_formatting():
    assert currency_utils.to_float("Rs ₹12.50") == 12.5
    assert currency_utils.to_float(7) == 7.0
    assert currency_utils.round_rupees("12.345") == 12.35
    assert currency_utils.as_money("Rs 3.50") == "3.50"
    assert currency_utils.as_money(3.5) == 3.5

    with pytest.raises(ValueError):
        currency_utils.to_float("not-money")
