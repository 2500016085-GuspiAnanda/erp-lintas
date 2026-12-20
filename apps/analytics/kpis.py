"""Angka-angka dashboard manajer. Semua dihitung langsung dari transaksi yang sudah diposting."""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import DecimalField, ExpressionWrapper, F, Q, Sum, Value
from django.db.models.functions import Coalesce, TruncWeek

from apps.inventory.models import StockBalance
from apps.master.models import Product
from apps.sales.models import SalesInvoice, SalesInvoiceLine

from .charts import nice_ticks

ZERO = Decimal("0")
MONEY = DecimalField(max_digits=18, decimal_places=2)
BOOKED = (SalesInvoice.Status.POSTED, SalesInvoice.Status.PAID)

PERIODS = {
    "bulan-ini": "Bulan ini",
    "bulan-lalu": "Bulan lalu",
    "kuartal": "Kuartal ini",
}


@dataclass
class Period:
    key: str
    label: str
    start: date
    end: date  # inklusif
    prev_start: date
    prev_end: date


def _month_start(d: date) -> date:
    return d.replace(day=1)


def _add_months(d: date, n: int) -> date:
    m = d.month - 1 + n
    return d.replace(year=d.year + m // 12, month=m % 12 + 1, day=1)


def resolve_period(key: str, today: date) -> Period:
    key = key if key in PERIODS else "bulan-ini"
    if key == "kuartal":
        start = date(today.year, (today.month - 1) // 3 * 3 + 1, 1)
        months = 3
    else:
        start = _month_start(today) if key == "bulan-ini" else _add_months(_month_start(today), -1)
        months = 1
    end = _add_months(start, months) - timedelta(days=1)
    prev_start = _add_months(start, -months)
    label = PERIODS[key]
    if key == "bulan-ini":
        # Bandingkan dengan rentang tanggal yang sama di bulan lalu supaya adil di tengah bulan.
        end = today
        prev_end = min(prev_start + (today - start), start - timedelta(days=1))
    else:
        prev_end = start - timedelta(days=1)
    return Period(key, label, start, end, prev_start, prev_end)


def _invoices(company, start, end):
    return SalesInvoice.objects.for_company(company).filter(status__in=BOOKED, date__range=(start, end))


def _revenue(company, start, end) -> Decimal:
    return _invoices(company, start, end).aggregate(v=Coalesce(Sum("total"), Value(ZERO), output_field=MONEY))["v"]


def _cogs(company, start, end) -> Decimal:
    cost = ExpressionWrapper(F("cost_at_sale") * F("qty"), output_field=MONEY)
    lines = SalesInvoiceLine.objects.filter(invoice__in=_invoices(company, start, end))
    return lines.aggregate(v=Coalesce(Sum(cost), Value(ZERO), output_field=MONEY))["v"]


def growth(current: Decimal, previous: Decimal):
    if not previous:
        return None
    return (current - previous) / previous * 100


def critical_stock(company, limit=8):
    """Produk aktif yang total stoknya di semua gudang <= stok minimum."""
    on_hand = Coalesce(Sum("balances__qty_on_hand"), Value(ZERO), output_field=MONEY)
    qs = (Product.objects.for_company(company).filter(is_active=True, min_stock__gt=0)
          .annotate(on_hand=on_hand).filter(on_hand__lte=F("min_stock"))
          .order_by(ExpressionWrapper(F("on_hand") - F("min_stock"), output_field=MONEY), "name"))
    rows = list(qs[:limit])
    for p in rows:
        p.shortfall = max(p.min_stock * 2 - p.on_hand, ZERO)  # isi ulang sampai 2x stok minimum
    return qs.count(), rows


def overdue_receivables(company, today, days=30):
    qs = SalesInvoice.objects.for_company(company).filter(
        status=SalesInvoice.Status.POSTED, due_date__lt=today - timedelta(days=days))
    agg = qs.aggregate(total=Coalesce(Sum(F("total") - F("paid_amount"), output_field=MONEY), Value(ZERO),
                                      output_field=MONEY))
    return agg["total"], qs.count()


def weekly_revenue(company, today, weeks=12):
    """Omzet per minggu (Senin–Minggu) untuk `weeks` minggu terakhir, termasuk minggu kosong."""
    this_monday = today - timedelta(days=today.weekday())
    first = this_monday - timedelta(weeks=weeks - 1)
    data = dict(_invoices(company, first, today).annotate(week=TruncWeek("date")).values("week")
                .annotate(v=Sum("total")).values_list("week", "v"))
    # TruncWeek mengembalikan datetime di sebagian database, date di yang lain.
    data = {(k.date() if hasattr(k, "date") else k): v for k, v in data.items()}
    mondays = [first + timedelta(weeks=i) for i in range(weeks)]
    return [{"week": monday, "value": data.get(monday, ZERO)} for monday in mondays]


def top_products(company, start, end, limit=5):
    amount = ExpressionWrapper(F("qty") * F("unit_price") * (Value(Decimal("100")) - F("discount_pct"))
                               / Value(Decimal("100")), output_field=MONEY)
    return list(SalesInvoiceLine.objects.filter(invoice__in=_invoices(company, start, end))
                .values("product__name").annotate(total_qty=Sum("qty"), amount=Sum(amount)).order_by("-amount")[:limit])


def dashboard(company, period: Period, today: date) -> dict:
    revenue = _revenue(company, period.start, period.end)
    prev_revenue = _revenue(company, period.prev_start, period.prev_end)
    gross = revenue - _cogs(company, period.start, period.end)
    critical_count, critical_rows = critical_stock(company)
    overdue_total, overdue_count = overdue_receivables(company, today)
    return {
        "revenue": revenue, "revenue_growth": growth(revenue, prev_revenue),
        "gross_profit": gross, "margin": (gross / revenue * 100) if revenue else None,
        "critical_count": critical_count, "critical_rows": critical_rows,
        "overdue_total": overdue_total, "overdue_count": overdue_count,
        "weekly": weekly_revenue(company, today),
        "top_products": top_products(company, period.start, period.end),
        "invoice_count": _invoices(company, period.start, period.end).count(),
    }


def has_sales(company) -> bool:
    return SalesInvoice.objects.for_company(company).filter(status__in=BOOKED).exists()


def bar_chart(points, width=1000, height=260, pad_left=56, pad_bottom=28, pad_top=12):
    """Geometri grafik batang SVG (dihitung di server, tanpa library JS)."""
    tick_values, top = nice_ticks(max((float(p["value"]) for p in points), default=0))
    plot_w, plot_h = width - pad_left - 8, height - pad_top - pad_bottom
    base = pad_top + plot_h
    slot = plot_w / len(points)
    bar_w = max(min(slot * 0.7, 56), 4)
    bars = []
    for i, p in enumerate(points):
        h = float(p["value"]) / top * plot_h
        x = pad_left + i * slot + (slot - bar_w) / 2
        r = min(4, h, bar_w / 2)  # sudut atas membulat, tidak lebih dari tinggi batang
        top_y = base - h
        d = (f"M{x:.1f},{base:.1f} V{top_y + r:.1f} Q{x:.1f},{top_y:.1f} {x + r:.1f},{top_y:.1f} "
             f"H{x + bar_w - r:.1f} Q{x + bar_w:.1f},{top_y:.1f} {x + bar_w:.1f},{top_y + r:.1f} V{base:.1f} Z")
        bars.append({**p, "d": d if h > 0 else "", "x": round(x, 1), "y": round(top_y, 1), "w": round(bar_w, 1),
                     "h": round(h, 1), "slot_x": round(pad_left + i * slot, 1), "slot_w": round(slot, 1),
                     "label_x": round(x + bar_w / 2, 1)})
    ticks = [{"value": v, "y": round(base - v / top * plot_h, 1)} for v in tick_values]
    return {"width": width, "height": height, "bars": bars, "ticks": ticks, "left": pad_left,
            "right": width - 8, "baseline": base, "top": pad_top, "plot_h": plot_h,
            "label_y": height - 8}
