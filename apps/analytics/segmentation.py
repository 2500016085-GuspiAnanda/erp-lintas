"""Segmentasi pelanggan: skor RFM (Recency, Frequency, Monetary) lalu K-Means.

Alur:
1. Ambil faktur yang sudah diposting dalam rentang data (default 12 bulan).
2. Hitung per pelanggan: hari sejak belanja terakhir (R), jumlah faktur (F), total belanja (M).
3. Fitur distandarkan (F dan M di-log dulu karena sebarannya miring), lalu K-Means.
4. Setiap cluster diberi nama bisnis berdasarkan rata-ratanya, bukan nomor cluster.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pandas as pd
from django.db.models import Count, Max, Min, Sum
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from apps.sales.models import SalesInvoice

from .kpis import BOOKED

LOYAL, POTENTIAL, AT_RISK, NEW = "setia", "potensial", "berisiko", "baru"

SEGMENTS = {
    LOYAL: {"label": "Setia", "action": "Program loyalitas dan akses awal produk baru",
            "why": "Sering belanja, nilainya besar, dan baru-baru ini kembali."},
    POTENTIAL: {"label": "Potensial", "action": "Bundling produk dan voucher untuk belanja berikutnya",
                "why": "Masih aktif, tetapi frekuensi dan nilai belanjanya belum sebesar pelanggan setia."},
    AT_RISK: {"label": "Berisiko hilang", "action": "Hubungi lewat WhatsApp dengan promo khusus minggu ini",
              "why": "Dulu belanja, tetapi sudah lama tidak kembali."},
    NEW: {"label": "Baru", "action": "Sapa dan beri alasan untuk pembelian kedua",
          "why": "Belanja pertamanya baru-baru ini."},
}
ORDER = [LOYAL, POTENTIAL, AT_RISK, NEW]

MIN_CUSTOMERS = 20
MIN_HISTORY_DAYS = 90


class NotEnoughData(ValueError):
    pass


@dataclass
class Result:
    table: pd.DataFrame  # kolom: customer_id, recency, frequency, monetary, first, last, segment
    summary: dict


def rfm_table(company, today: date, months: int = 12) -> pd.DataFrame:
    start = today - timedelta(days=round(months * 30.4))
    rows = (SalesInvoice.objects.for_company(company)
            .filter(status__in=BOOKED, date__range=(start, today))
            .values("customer_id")
            .annotate(frequency=Count("id"), monetary=Sum("total"), first=Min("date"), last=Max("date")))
    df = pd.DataFrame.from_records(list(rows), columns=["customer_id", "frequency", "monetary", "first", "last"])
    if df.empty:
        return df
    df["monetary"] = df["monetary"].astype(float)
    df["recency"] = [(today - d).days for d in df["last"]]
    df["tenure"] = [(today - d).days for d in df["first"]]
    return df


def _name_clusters(df: pd.DataFrame, labels: np.ndarray) -> dict[int, str]:
    """Beri nama bisnis ke setiap cluster berdasarkan rata-rata RFM-nya."""
    stats = df.assign(cluster=labels).groupby("cluster").agg(
        recency=("recency", "mean"), frequency=("frequency", "mean"), monetary=("monetary", "mean"),
        tenure=("tenure", "mean"))
    z = (stats - stats.mean()) / stats.std(ddof=0).replace(0, 1)
    remaining = list(stats.index)
    names = {}

    def take(cluster, name):
        names[cluster] = name
        remaining.remove(cluster)

    take(stats.loc[remaining, "recency"].idxmax(), AT_RISK)
    if remaining:
        value = z.loc[remaining, "frequency"] + z.loc[remaining, "monetary"]
        take(value.idxmax(), LOYAL)
    if len(remaining) >= 2:
        take(stats.loc[remaining, "tenure"].idxmin(), NEW)
    for cluster in list(remaining):
        take(cluster, POTENTIAL)
    return names


def segment(df: pd.DataFrame, k: int = 4, seed: int = 42) -> Result:
    if len(df) < MIN_CUSTOMERS:
        raise NotEnoughData(f"Butuh minimal {MIN_CUSTOMERS} pelanggan yang pernah belanja, baru ada {len(df)}.")
    history = (df["last"].max() - df["first"].min()).days
    if history < MIN_HISTORY_DAYS:
        raise NotEnoughData(f"Butuh riwayat penjualan minimal 3 bulan, baru ada {history} hari.")
    features = np.column_stack([df["recency"], np.log1p(df["frequency"]), np.log1p(df["monetary"])])
    X = StandardScaler().fit_transform(features)
    k = max(2, min(k, len(df) // 5))
    model = KMeans(n_clusters=k, n_init=10, random_state=seed).fit(X)
    names = _name_clusters(df, model.labels_)
    df = df.assign(segment=[names[c] for c in model.labels_])
    total_m = df["monetary"].sum() or 1
    per = df.groupby("segment").agg(customers=("customer_id", "count"), monetary=("monetary", "sum"),
                                    avg_monetary=("monetary", "mean"), avg_recency=("recency", "mean"),
                                    avg_frequency=("frequency", "mean"))
    segments = []
    for key in ORDER:
        if key not in per.index:
            continue
        row = per.loc[key]
        segments.append({
            "key": key, **SEGMENTS[key], "customers": int(row["customers"]),
            "share": round(row["customers"] / len(df) * 100, 1),
            "revenue_share": round(row["monetary"] / total_m * 100, 1),
            "avg_monetary": round(float(row["avg_monetary"])), "avg_recency": round(float(row["avg_recency"])),
            "avg_frequency": round(float(row["avg_frequency"]), 1),
        })
    summary = {
        "customers": len(df), "k": k, "silhouette": round(float(silhouette_score(X, model.labels_)), 2),
        "data_from": df["first"].min().isoformat(), "data_until": df["last"].max().isoformat(),
        "segments": segments,
    }
    return Result(df, summary)


def insights(summary: dict) -> list[str]:
    """Penjelasan singkat dalam bahasa sehari-hari."""
    by_key = {s["key"]: s for s in summary["segments"]}
    out = []
    if LOYAL in by_key:
        s = by_key[LOYAL]
        out.append(f"Pelanggan setia hanya {_num(s['share'])}% dari total, tetapi menyumbang sekitar "
                   f"{_num(s['revenue_share'])}% omzet. Jaga mereka dengan program loyalitas.")
    if AT_RISK in by_key:
        s = by_key[AT_RISK]
        out.append(f"{s['customers']} pelanggan berisiko hilang: rata-rata sudah {s['avg_recency']} hari tidak "
                   f"kembali. Ini peluang tercepat untuk menaikkan omzet.")
    biggest = max(summary["segments"], key=lambda s: s["customers"])
    if biggest["key"] == POTENTIAL:
        out.append("Segmen potensial paling besar. Voucher untuk pembelian berikutnya bisa mendorong mereka "
                   "menjadi pelanggan setia.")
    if NEW in by_key:
        out.append(f"{by_key[NEW]['customers']} pelanggan baru belanja pertama kali belakangan ini. "
                   f"Sapa mereka dalam 2 minggu pertama.")
    return out


def _num(x) -> str:
    return f"{x:g}".replace(".", ",")


def to_decimal(x) -> Decimal:
    return Decimal(str(round(float(x), 2)))
