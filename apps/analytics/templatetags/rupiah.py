from decimal import ROUND_HALF_UP, Decimal

from django import template

register = template.Library()


def _id_number(value, digits: int) -> str:
    value = Decimal(str(value)).quantize(Decimal(1).scaleb(-digits), ROUND_HALF_UP)
    text = f"{value:,.{digits}f}"
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


@register.filter
def rp_short(value) -> str:
    """412500000 -> 'Rp 412,5 jt'. Format angka Indonesia (koma desimal)."""
    if value in (None, ""):
        return "–"
    v = Decimal(value)
    sign = "-" if v < 0 else ""
    v = abs(v)
    for size, suffix in ((Decimal("1e12"), "T"), (Decimal("1e9"), "M"), (Decimal("1e6"), "jt"), (Decimal("1e3"), "rb")):
        if v >= size:
            number = _id_number(v / size, 1).removesuffix(",0")
            return f"{sign}Rp {number} {suffix}"
    return f"{sign}Rp {_id_number(v, 0)}"


@register.filter
def pct(value, digits=1) -> str:
    if value is None:
        return "–"
    return _id_number(value, int(digits)) + "%"
