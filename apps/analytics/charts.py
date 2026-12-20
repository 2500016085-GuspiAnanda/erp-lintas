"""Geometri grafik SVG yang dihitung di server (tanpa library JavaScript)."""

import math
import random


def nice_ticks(peak: float, count: int = 4):
    peak = peak if peak > 0 else 1
    raw = peak / count
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    top = step * math.ceil(peak / step)
    return [step * k for k in range(int(round(top / step)) + 1)], top


def scatter(points, highlight, width=1000, height=300, left=64, bottom=40, top_pad=12, right=16, limit=600):
    """Recency (sumbu datar) vs total belanja (sumbu tegak). Segmen terpilih diberi warna, sisanya abu-abu."""
    if len(points) > limit:
        points = random.Random(1).sample(points, limit)
    xs, x_top = nice_ticks(max((p["recency_days"] for p in points), default=1), 4)
    ys, y_top = nice_ticks(max((float(p["monetary"]) for p in points), default=1), 4)
    plot_w, plot_h = width - left - right, height - top_pad - bottom

    def px(v):
        return round(left + v / x_top * plot_w, 1)

    def py(v):
        return round(top_pad + plot_h - v / y_top * plot_h, 1)

    dots = [{"x": px(p["recency_days"]), "y": py(float(p["monetary"])), "on": p["segment"] == highlight,
             "recency": p["recency_days"], "monetary": p["monetary"]} for p in points]
    dots.sort(key=lambda d: d["on"])  # titik terpilih digambar paling atas
    return {"width": width, "height": height, "dots": dots, "left": left, "right": width - right,
            "top": top_pad, "baseline": top_pad + plot_h,
            "x_ticks": [{"v": v, "x": px(v)} for v in xs], "y_ticks": [{"v": v, "y": py(v)} for v in ys]}
