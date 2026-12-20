from decimal import Decimal

from django.db import models

from apps.core.models import TenantModel
from apps.master.models import MONEY, QTY, Product, Warehouse


class StockMovement(TenantModel):
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="movements")
    warehouse = models.ForeignKey(Warehouse, on_delete=models.PROTECT, related_name="movements")
    date = models.DateField("tanggal")
    qty_in = models.DecimalField(default=Decimal("0"), **QTY)
    qty_out = models.DecimalField(default=Decimal("0"), **QTY)
    unit_cost = models.DecimalField(default=Decimal("0"), **MONEY)
    source_type = models.CharField(max_length=40)
    source_id = models.PositiveBigIntegerField(null=True, blank=True)
    note = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-date", "-id"]


class StockBalance(TenantModel):
    """Saldo stok per produk per gudang, diperbarui setiap mutasi (average cost)."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="balances")
    warehouse = models.ForeignKey(Warehouse, on_delete=models.CASCADE, related_name="balances")
    qty_on_hand = models.DecimalField(default=Decimal("0"), **QTY)
    avg_cost = models.DecimalField(default=Decimal("0"), **MONEY)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["product", "warehouse"], name="unique_balance")]

    @property
    def value(self) -> Decimal:
        return self.qty_on_hand * self.avg_cost
