"""Tugas analisis. Dijalankan oleh worker RQ, atau langsung jika Redis tidak dipakai."""

import logging

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from . import segmentation as seg
from .models import AnalysisRun, CustomerSegment

log = logging.getLogger(__name__)


def enqueue(run: AnalysisRun) -> None:
    if settings.ANALYTICS_ASYNC:
        import django_rq

        transaction.on_commit(lambda: django_rq.enqueue(run_analysis, run.pk))
    else:
        run_analysis(run.pk)


def _step(run, n):
    run.step = n
    run.save(update_fields=["step", "updated_at"])


def run_analysis(run_id: int) -> None:
    run = AnalysisRun.objects.select_related("company").get(pk=run_id)
    run.status, run.started_at = AnalysisRun.Status.RUNNING, timezone.now()
    run.save(update_fields=["status", "started_at", "updated_at"])
    try:
        today = timezone.localdate()
        _step(run, 1)
        df = seg.rfm_table(run.company, today, months=run.params.get("months", 12))
        _step(run, 2)
        result = seg.segment(df, k=run.params.get("k", 4))
        _step(run, 3)
        with transaction.atomic():
            CustomerSegment.objects.bulk_create(
                CustomerSegment(company=run.company, run=run, customer_id=r.customer_id, segment=r.segment,
                                recency_days=r.recency, frequency=r.frequency, monetary=seg.to_decimal(r.monetary),
                                first_purchase=r.first, last_purchase=r.last)
                for r in result.table.itertuples())
            run.result = {**result.summary, "insights": seg.insights(result.summary)}
            run.status = AnalysisRun.Status.DONE
    except seg.NotEnoughData as e:
        run.status, run.error = AnalysisRun.Status.FAILED, str(e)
    except Exception:  # noqa: BLE001 - kesalahan tak terduga dicatat, pengguna dapat pesan umum
        log.exception("Analisis %s gagal", run_id)
        run.status, run.error = AnalysisRun.Status.FAILED, "Terjadi kesalahan saat menghitung. Coba lagi nanti."
    run.finished_at = timezone.now()
    run.save()
