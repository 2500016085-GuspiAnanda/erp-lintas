from decimal import Decimal

from django.db import models

from apps.core.models import TenantModel
from apps.master.models import MONEY, QTY, Customer, Product, Warehouse


class SalesInvoice(TenantModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        POSTED = "posted", "Diposting"
        PAID = "paid", "Lunas"

    number = models.CharField("nomor", max_length=30, blank=True)
    date = models.DateField("tanggal")
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, verbose_name="pelanggan", related_name="invoices")
    warehouse = models.ForeignKey(Warehouse, on_delete=models.PROTECT, verbose_name="gudang")
    due_date = models.DateField("jatuh tempo")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    total = models.DecimalField(default=Decimal("0"), **MONEY)
    paid_amount = models.DecimalField(default=Decimal("0"), **MONEY)
    notes = models.CharField("catatan", max_length=255, blank=True)
    posted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "faktur penjualan"
        verbose_name_plural = "faktur penjualan"
        ordering = ["-date", "-id"]

    def __str__(self) -> str:
        return self.number or f"Draft #{self.pk}"

    @property
    def outstanding(self) -> Decimal:
        return self.total - self.paid_amount

    def recalc_total(self) -> Decimal:
        self.total = sum((line.line_total for line in self.lines.all()), Decimal("0"))
        return self.total


class SalesInvoiceLine(models.Model):
    invoice = models.ForeignKey(SalesInvoice, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, verbose_name="produk")
    qty = models.DecimalField("qty", **QTY)
    unit_price = models.DecimalField("harga", **MONEY)
    discount_pct = models.DecimalField("diskon %", max_digits=5, decimal_places=2, default=Decimal("0"))
    cost_at_sale = models.DecimalField(default=Decimal("0"), **MONEY)

    @property
    def line_total(self) -> Decimal:
        gross = self.qty * self.unit_price
        return (gross - gross * self.discount_pct / Decimal("100")).quantize(Decimal("0.01"))


class CustomerPayment(TenantModel):
    class Method(models.TextChoices):
        CASH = "1101", "Kas"
        BANK = "1102", "Bank"

    invoice = models.ForeignKey(SalesInvoice, on_delete=models.PROTECT, related_name="payments")
    date = models.DateField("tanggal")
    amount = models.DecimalField("jumlah", **MONEY)
    method = models.CharField("diterima di", max_length=4, choices=Method.choices, default=Method.BANK)

    class Meta:
        ordering = ["-date", "-id"]
