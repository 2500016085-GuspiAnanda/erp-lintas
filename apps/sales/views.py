from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.core.permissions import can_access, company_required, role_required
from apps.inventory.models import StockBalance
from apps.inventory.services import InsufficientStock

from . import services
from .forms import InvoiceForm, LineFormSet, PaymentForm
from .models import SalesInvoice


def _invoice(request, pk):
    return get_object_or_404(SalesInvoice.objects.for_company(request.company).select_related("customer", "warehouse"),
                             pk=pk)


@company_required
def invoice_list(request):
    qs = SalesInvoice.objects.for_company(request.company).select_related("customer")
    status = request.GET.get("status", "")
    if status:
        qs = qs.filter(status=status)
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(number__icontains=q) | Q(customer__name__icontains=q))
    page = Paginator(qs, 50).get_page(request.GET.get("page"))
    return render(request, "sales/list.html", {
        "invoices": page, "page": page, "q": q, "status": status, "statuses": SalesInvoice.Status.choices,
        "can_edit": can_access(request.membership, "transactions"),
    })


@role_required("transactions")
def invoice_form(request, pk=None):
    invoice = _invoice(request, pk) if pk else SalesInvoice(company=request.company)
    if invoice.pk and invoice.status != SalesInvoice.Status.DRAFT:
        messages.error(request, "Faktur yang sudah diposting tidak bisa diubah.")
        return redirect("sales:detail", pk=invoice.pk)
    form = InvoiceForm(request.POST or None, instance=invoice, company=request.company)
    formset = LineFormSet(request.POST or None, instance=invoice, prefix="lines",
                          form_kwargs={"company": request.company})
    if request.method == "POST" and form.is_valid() and formset.is_valid():
        with transaction.atomic():
            invoice = form.save(commit=False)
            invoice.company = request.company
            invoice.created_by = invoice.created_by or request.user
            invoice.save()
            formset.instance = invoice
            formset.save()
            invoice.recalc_total()
            invoice.save(update_fields=["total"])
        messages.success(request, "Draft faktur disimpan.")
        return redirect("sales:detail", pk=invoice.pk)
    return render(request, "sales/form.html", {"form": form, "formset": formset, "invoice": invoice})


@company_required
def invoice_detail(request, pk):
    invoice = _invoice(request, pk)
    return render(request, "sales/detail.html", {
        "invoice": invoice, "lines": invoice.lines.select_related("product"),
        "payments": invoice.payments.all(),
        "payment_form": PaymentForm(initial={"amount": invoice.outstanding, "date": timezone.localdate()}),
        "can_edit": can_access(request.membership, "transactions"),
        "can_receive": can_access(request.membership, "finance"),
    })


@role_required("transactions")
def invoice_post(request, pk):
    """GET: ringkasan konfirmasi. POST: posting faktur."""
    invoice = _invoice(request, pk)
    if invoice.status != SalesInvoice.Status.DRAFT:
        return redirect("sales:detail", pk=invoice.pk)
    lines = list(invoice.lines.select_related("product"))
    if request.method == "POST":
        try:
            services.post_invoice(invoice, request.user)
        except (services.InvoiceError, InsufficientStock) as e:
            messages.error(request, f"Faktur belum diposting: {e}.")
        else:
            invoice.refresh_from_db()
            messages.success(request, f"Faktur {invoice.number} diposting. Stok dan jurnal sudah diperbarui.")
            return redirect("sales:detail", pk=invoice.pk)
    balances = {b.product_id: b.qty_on_hand for b in StockBalance.objects.for_company(request.company)
                .filter(warehouse=invoice.warehouse, product__in=[line.product for line in lines])}
    stock_rows = []
    for line in lines:
        on_hand = balances.get(line.product_id, 0)
        stock_rows.append({"line": line, "on_hand": on_hand, "short": line.qty > on_hand})
    return render(request, "sales/confirm_post.html", {
        "invoice": invoice, "stock_rows": stock_rows, "any_short": any(r["short"] for r in stock_rows),
        "total_qty": sum(line.qty for line in lines),
    })


@require_POST
@role_required("finance")
def invoice_payment(request, pk):
    invoice = _invoice(request, pk)
    form = PaymentForm(request.POST)
    if form.is_valid():
        try:
            services.receive_payment(invoice, request.user, **form.cleaned_data)
        except services.InvoiceError as e:
            messages.error(request, str(e))
        else:
            messages.success(request, "Pembayaran dicatat.")
    else:
        messages.error(request, "Periksa kembali jumlah dan tanggal pembayaran.")
    return redirect("sales:detail", pk=invoice.pk)
