from django.db import models

from apps.core.models import TenantModel
from apps.master.models import MONEY, Customer


class AnalysisRun(TenantModel):
    class Kind(models.TextChoices):
        SEGMENTATION = "segmentation", "Segmentasi pelanggan"

    class Status(models.TextChoices):
        QUEUED = "queued", "Menunggu antrean"
        RUNNING = "running", "Sedang berjalan"
        DONE = "done", "Selesai"
        FAILED = "failed", "Gagal"

    kind = models.CharField(max_length=30, choices=Kind.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.QUEUED)
    params = models.JSONField(default=dict, blank=True)
    result = models.JSONField(default=dict, blank=True)
    error = models.TextField(blank=True)
    step = models.PositiveSmallIntegerField(default=0)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    @property
    def in_progress(self) -> bool:
        return self.status in {self.Status.QUEUED, self.Status.RUNNING}


class CustomerSegment(TenantModel):
    """Hasil segmentasi per pelanggan untuk satu kali analisis."""

    run = models.ForeignKey(AnalysisRun, on_delete=models.CASCADE, related_name="segments")
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="segments")
    segment = models.CharField(max_length=20)
    recency_days = models.PositiveIntegerField()
    frequency = models.PositiveIntegerField()
    monetary = models.DecimalField(**MONEY)
    first_purchase = models.DateField()
    last_purchase = models.DateField()

    class Meta:
        ordering = ["-monetary"]
        indexes = [models.Index(fields=["run", "segment"])]
