"""Mutasi stok dengan metode rata-rata tertimbang (average cost)."""

from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction

from apps.accounting import models as acc
from apps.accounting.services import post_journal

from .models import StockBalance, StockMovement

CENT = Decimal("0.01")


class InsufficientStock(ValueError):
    def __init__(self, product, available, requested):
        self.product, self.available, self.requested = product, available, requested
        super().__init__(f"Stok {product.name} tinggal {available:g}, diminta {requested:g}")


def _locked_balance(company, product, warehouse) -> StockBalance:
    balance, _ = StockBalance.objects.get_or_create(company=company, product=product, warehouse=warehouse)
    return StockBalance.objects.select_for_update().get(pk=balance.pk)


@transaction.atomic
def receive(company, user, *, product, warehouse, qty, unit_cost, date, source_type, source_id=None, note=""):
    qty, unit_cost = Decimal(qty), Decimal(unit_cost)
    if qty <= 0:
        raise ValueError("Jumlah harus lebih dari 0")
    bal = _locked_balance(company, product, warehouse)
    total_value = bal.qty_on_hand * bal.avg_cost + qty * unit_cost
    bal.qty_on_hand += qty
    bal.avg_cost = (total_value / bal.qty_on_hand).quantize(CENT, ROUND_HALF_UP)
    bal.save()
    StockMovement.objects.create(company=company, created_by=user, product=product, warehouse=warehouse, date=date,
                                 qty_in=qty, unit_cost=unit_cost, source_type=source_type, source_id=source_id,
                                 note=note)
    return bal


@transaction.atomic
def issue(company, user, *, product, warehouse, qty, date, source_type, source_id=None) -> Decimal:
    """Kurangi stok. Mengembalikan harga pokok per unit yang dipakai."""
    qty = Decimal(qty)
    bal = _locked_balance(company, product, warehouse)
    if qty > bal.qty_on_hand:
        raise InsufficientStock(product, bal.qty_on_hand, qty)
    bal.qty_on_hand -= qty
    bal.save()
    StockMovement.objects.create(company=company, created_by=user, product=product, warehouse=warehouse, date=date,
                                 qty_out=qty, unit_cost=bal.avg_cost, source_type=source_type, source_id=source_id)
    return bal.avg_cost


@transaction.atomic
def opening_stock(company, user, *, product, warehouse, qty, unit_cost, date):
    """Stok awal saat mulai memakai aplikasi: Persediaan (D) vs Modal/saldo awal (K)."""
    bal = receive(company, user, product=product, warehouse=warehouse, qty=qty, unit_cost=unit_cost, date=date,
                  source_type="OpeningStock", note="Stok awal")
    value = (Decimal(qty) * Decimal(unit_cost)).quantize(CENT, ROUND_HALF_UP)
    post_journal(company, user, date=date, description=f"Stok awal {product.name}",
                 lines=[(acc.INVENTORY, value, 0), (acc.OPENING_EQUITY, 0, value)])
    return bal
