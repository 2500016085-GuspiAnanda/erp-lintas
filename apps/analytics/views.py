from io import BytesIO

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from openpyxl import Workbook
from openpyxl.styles import Font

from apps.core.permissions import role_required

from . import segmentation as seg
from . import tasks
from .charts import scatter
from .models import AnalysisRun


def _runs(company):
    return AnalysisRun.objects.for_company(company).filter(kind=AnalysisRun.Kind.SEGMENTATION)


@role_required("analytics")
def segmentation(request):
    runs = _runs(request.company)
    latest = runs.first()
    done = runs.filter(status=AnalysisRun.Status.DONE).exclude(result={}).first()
    ctx = {"latest": latest, "done": done, "months_choices": [3, 6, 12, 24]}
    if done:
        key = request.GET.get("segmen")
        keys = [s["key"] for s in done.result["segments"]]
        key = key if key in keys else (seg.AT_RISK if seg.AT_RISK in keys else keys[0])
        rows = done.segments.select_related("customer")
        ctx.update({
            "selected": next(s for s in done.result["segments"] if s["key"] == key),
            "customers": rows.filter(segment=key)[:50],
            "chart": scatter(list(rows.values("segment", "recency_days", "monetary")), key),
            "age_days": (timezone.now() - done.finished_at).days,
        })
    if request.htmx and request.GET.get("status"):
        if latest and latest.in_progress:
            return render(request, "analytics/_run_status.html", ctx)
        return HttpResponse(headers={"HX-Refresh": "true"})
    return render(request, "analytics/segmentation.html", ctx)


@require_POST
@role_required("analytics")
def run_segmentation(request):
    if _runs(request.company).filter(status__in=[AnalysisRun.Status.QUEUED, AnalysisRun.Status.RUNNING]).exists():
        messages.error(request, "Analisis sebelumnya masih berjalan. Tunggu sampai selesai.")
        return redirect("analytics:segmentation")
    try:
        months = int(request.POST.get("months", 12))
    except ValueError:
        months = 12
    run = AnalysisRun.objects.create(company=request.company, created_by=request.user,
                                     kind=AnalysisRun.Kind.SEGMENTATION,
                                     params={"months": months if months in (3, 6, 12, 24) else 12, "k": 4})
    tasks.enqueue(run)
    run.refresh_from_db()
    if run.status == AnalysisRun.Status.FAILED:
        messages.error(request, f"Analisis belum bisa dijalankan. {run.error}")
    elif run.status == AnalysisRun.Status.DONE:
        messages.success(request, "Analisis selesai.")
    return redirect("analytics:segmentation")


def _force_text(cells) -> None:
    """Simpan semua teks sebagai teks biasa.

    openpyxl menganggap teks berawalan "=" sebagai formula. Nama atau kota pelanggan
    diisi pengguna, jadi tanpa ini seseorang bisa menanam formula (misalnya HYPERLINK
    yang mengirim isi sel ke situs luar) yang aktif saat file dibuka di Excel.
    """
    for cell in cells:
        if isinstance(cell.value, str):
            cell.data_type = "s"


@role_required("analytics")
def export_segments(request, pk):
    run = get_object_or_404(_runs(request.company), pk=pk, status=AnalysisRun.Status.DONE)
    key = request.GET.get("segmen")
    labels = {k: v["label"] for k, v in seg.SEGMENTS.items()}
    rows = run.segments.select_related("customer")
    if key in labels:
        rows = rows.filter(segment=key)
    wb = Workbook()
    ws = wb.active
    ws.title = "Segmen pelanggan"
    header = ["Kode", "Nama", "Telepon", "Kota", "Segmen", "Hari sejak belanja terakhir", "Jumlah faktur",
              "Total belanja", "Belanja pertama", "Belanja terakhir", "Saran tindakan"]
    ws.append(header)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for r in rows:
        c = r.customer
        ws.append([c.code, c.name, c.phone, c.city, labels[r.segment], r.recency_days, r.frequency,
                   float(r.monetary), r.first_purchase, r.last_purchase, seg.SEGMENTS[r.segment]["action"]])
        _force_text(ws[ws.max_row])
    for col, width in zip("ABCDEFGHIJK", [10, 28, 16, 16, 16, 14, 12, 16, 14, 14, 48]):
        ws.column_dimensions[col].width = width
    buf = BytesIO()
    wb.save(buf)
    name = f"segmen-{key or 'semua'}-{run.finished_at:%Y%m%d}.xlsx"
    resp = HttpResponse(buf.getvalue(),
                        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    resp["Content-Disposition"] = f'attachment; filename="{name}"'
    return resp
