"""Posting faktur penjualan dan penerimaan pembayaran.

Posting dijalankan dalam satu transaksi database: stok berkurang, harga pokok
dicatat per baris, dan jurnal dibuat. Jika satu langkah gagal (misalnya stok
kurang), semuanya dibatalkan.
"""

from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.accounting import models as acc
from apps.accounting.services import post_journal
from apps.inventory import services as stock

from .models import CustomerPayment, SalesInvoice


class InvoiceError(ValueError):
    pass


def _next_number(invoice: SalesInvoice) -> str:
    prefix = f"INV-{invoice.date:%y%m}-"
    last = (SalesInvoice.objects.for_company(invoice.company).filter(number__startswith=prefix)
            .order_by("-number").values_list("number", flat=True).first())
    seq = int(last.rsplit("-", 1)[1]) + 1 if last else 1
    return f"{prefix}{seq:04d}"


@transaction.atomic
def post_invoice(invoice: SalesInvoice, user) -> SalesInvoice:
    invoice = SalesInvoice.objects.select_for_update().get(pk=invoice.pk)
    if invoice.status != SalesInvoice.Status.DRAFT:
        raise InvoiceError("Faktur ini sudah diposting.")
    lines = list(invoice.lines.select_related("product"))
    if not lines:
        raise InvoiceError("Faktur belum punya baris produk.")

    cogs = Decimal("0")
    for line in lines:
        line.cost_at_sale = stock.issue(
            invoice.company, user, product=line.product, warehouse=invoice.warehouse, qty=line.qty,
            date=invoice.date, source_type="SalesInvoice", source_id=invoice.pk,
        )
        line.save(update_fields=["cost_at_sale"])
        cogs += (line.cost_at_sale * line.qty).quantize(Decimal("0.01"))

    invoice.recalc_total()
    invoice.number = _next_number(invoice)
    invoice.status = SalesInvoice.Status.POSTED
    invoice.posted_at = timezone.now()
    invoice.save()

    post_journal(invoice.company, user, date=invoice.date, source=invoice,
                 description=f"Penjualan {invoice.number} - {invoice.customer.name}",
                 lines=[(acc.RECEIVABLE, invoice.total, 0), (acc.SALES, 0, invoice.total),
                        (acc.COGS, cogs, 0), (acc.INVENTORY, 0, cogs)])
    return invoice


@transaction.atomic
def receive_payment(invoice: SalesInvoice, user, *, amount, date, method) -> CustomerPayment:
    invoice = SalesInvoice.objects.select_for_update().get(pk=invoice.pk)
    amount = Decimal(amount)
    if invoice.status == SalesInvoice.Status.DRAFT:
        raise InvoiceError("Posting faktur dulu sebelum mencatat pembayaran.")
    if amount <= 0 or amount > invoice.outstanding:
        raise InvoiceError(f"Jumlah harus antara 1 dan sisa tagihan {invoice.outstanding:,.0f}.")
    payment = CustomerPayment.objects.create(company=invoice.company, created_by=user, invoice=invoice,
                                             date=date, amount=amount, method=method)
    invoice.paid_amount += amount
    if invoice.outstanding == 0:
        invoice.status = SalesInvoice.Status.PAID
    invoice.save(update_fields=["paid_amount", "status", "updated_at"])
    post_journal(invoice.company, user, date=date, source=payment,
                 description=f"Pembayaran {invoice.number} - {invoice.customer.name}",
                 lines=[(method, amount, 0), (acc.RECEIVABLE, 0, amount)])
    return payment
