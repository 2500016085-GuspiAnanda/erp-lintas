from django.db import models

from apps.core.models import TenantModel


class ImportJob(TenantModel):
    class Status(models.TextChoices):
        UPLOADED = "uploaded", "Diunggah"
        VALIDATED = "validated", "Divalidasi"
        DONE = "done", "Selesai"

    target = models.CharField("jenis data", max_length=30)
    file = models.FileField(upload_to="imports/%Y/%m/")
    original_name = models.CharField(max_length=255)
    columns = models.JSONField(default=list)
    mapping = models.JSONField(default=dict)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.UPLOADED)
    total_rows = models.PositiveIntegerField(default=0)
    valid_rows = models.PositiveIntegerField(default=0)
    errors = models.JSONField(default=list)  # [{"row": 5, "message": "..."}]
    created_count = models.PositiveIntegerField(default=0)
    updated_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Impor {self.target} {self.original_name}"
