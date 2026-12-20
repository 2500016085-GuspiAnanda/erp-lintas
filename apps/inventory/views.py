from django.contrib import messages
from django.db.models import F, Q
from django.shortcuts import redirect, render

from apps.core.permissions import can_access, company_required, role_required

from . import services
from .forms import OpeningStockForm
from .models import StockBalance, StockMovement


@company_required
def stock_list(request):
    qs = (StockBalance.objects.for_company(request.company).select_related("product", "warehouse")
          .order_by("product__name", "warehouse__name"))
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(product__name__icontains=q) | Q(product__sku__icontains=q))
    critical_only = request.GET.get("kritis") == "1"
    if critical_only:
        qs = qs.filter(qty_on_hand__lte=F("product__min_stock"))
    rows = list(qs[:500])
    return render(request, "inventory/list.html", {
        "rows": rows, "q": q, "critical_only": critical_only,
        "total_value": sum((r.value for r in rows), 0),
        "critical_count": sum(1 for r in rows if r.qty_on_hand <= r.product.min_stock),
        "can_edit": can_access(request.membership, "transactions"),
    })


@company_required
def movement_list(request):
    moves = (StockMovement.objects.for_company(request.company).select_related("product", "warehouse")[:200])
    return render(request, "inventory/movements.html", {"moves": moves})


@role_required("transactions")
def opening_stock(request):
    form = OpeningStockForm(request.POST or None, company=request.company)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        services.opening_stock(request.company, request.user, product=d["product"], warehouse=d["warehouse"],
                               qty=d["qty"], unit_cost=d["unit_cost"], date=d["date"])
        messages.success(request, f"Stok awal {d['product'].name} dicatat: {d['qty']:g} {d['product'].unit}.")
        if "lagi" in request.POST:
            return redirect("inventory:opening")
        return redirect("inventory:list")
    return render(request, "inventory/opening.html", {"form": form})
