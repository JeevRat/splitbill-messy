import re
from decimal import Decimal, InvalidOperation


_MONEY_PATTERN = re.compile(r"^[0-9]+\.[0-9]{2}$")


def parse_money(value):
    if not isinstance(value, str) or not _MONEY_PATTERN.fullmatch(value):
        raise ValueError("amount")
    try:
        amount = Decimal(value)
    except InvalidOperation:
        raise ValueError("amount")
    if amount <= 0:
        raise ValueError("amount")
    return int(amount * 100)


def to_float(value):
    return parse_money(value) / 100


def round_rupees(value):
    return parse_money(value) / 100


def as_money(value):
    if isinstance(value, str):
        cents = parse_money(value)
    else:
        try:
            cents = int(Decimal(str(value)) * 100)
        except (InvalidOperation, ValueError):
            raise ValueError("amount")
    return f"{cents // 100}.{cents % 100:02d}"
