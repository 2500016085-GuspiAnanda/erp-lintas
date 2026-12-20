"""Model inti: perusahaan (tenant), keanggotaan pengguna, dan log aktivitas.

Setiap tabel bisnis di app lain mewarisi `TenantModel`, sehingga datanya selalu
terikat ke satu perusahaan dan bisa difilter otomatis lewat `for_company()`.
"""

from django.conf import settings
from django.db import models


class Company(models.Model):
    name = models.CharField("nama perusahaan", max_length=150)
    npwp = models.CharField("NPWP", max_length=30, blank=True)
    address = models.TextField("alamat", blank=True)
    currency = models.CharField("mata uang", max_length=3, default="IDR")
    fiscal_year_start = models.PositiveSmallIntegerField("awal tahun buku (bulan)", default=1)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "perusahaan"
        verbose_name_plural = "perusahaan"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Role(models.TextChoices):
    OWNER = "owner", "Owner"
    MANAGER = "manager", "Manajer"
    FINANCE = "finance", "Finance"
    ADMIN = "admin", "Admin"


class Membership(models.Model):
    """Menghubungkan pengguna ke perusahaan dengan satu peran."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships")
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField("peran", max_length=20, choices=Role.choices, default=Role.ADMIN)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "keanggotaan"
        verbose_name_plural = "keanggotaan"
        constraints = [models.UniqueConstraint(fields=["user", "company"], name="unique_user_company")]

    def __str__(self) -> str:
        return f"{self.user} @ {self.company} ({self.get_role_display()})"


class TenantQuerySet(models.QuerySet):
    def for_company(self, company):
        return self.filter(company=company)


class TenantModel(models.Model):
    """Dasar semua tabel bisnis: wajib punya perusahaan pemilik."""

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    objects = TenantQuerySet.as_manager()

    class Meta:
        abstract = True


class AuditLog(models.Model):
    """Catatan siapa mengubah apa. Diisi oleh service layer di tiap app."""

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="audit_logs")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=30)
    object_type = models.CharField(max_length=60)
    object_id = models.CharField(max_length=40)
    changes = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.action} {self.object_type}#{self.object_id}"
