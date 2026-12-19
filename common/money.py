from decimal import Decimal, ROUND_HALF_UP
from typing import Union

NumberLike = Union[Decimal, int, float, str]

TWO_PLACES = Decimal("0.01")


def to_decimal(value: NumberLike, default: str = "0.00") -> Decimal:
    if value is None or value == "":
        return Decimal(default)
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def round2(value: NumberLike) -> Decimal:
    return to_decimal(value).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
