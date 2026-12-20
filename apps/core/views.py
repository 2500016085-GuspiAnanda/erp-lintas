from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.analytics import kpis
from apps.analytics.models import AnalysisRun
from apps.inventory.models import StockBalance
from apps.master.models import Product

from .forms import CompanyForm, SignupForm
from .middleware import SESSION_KEY
from .models import Membership, Role
from .permissions import company_required


def signup(request):
    if request.user.is_authenticated:
        return redirect("core:home")
    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("core:create_company")
    return render(request, "registration/signup.html", {"form": form})


@login_required
def create_company(request):
    form = CompanyForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            company = form.save()
            Membership.objects.create(user=request.user, company=company, role=Role.OWNER)
        request.session[SESSION_KEY] = company.id
        messages.success(request, f"Perusahaan {company.name} dibuat. Selamat datang!")
        return redirect("core:home")
    return render(request, "core/create_company.html", {"form": form})


@login_required
def no_company(request):
    if request.company is not None:
        return redirect("core:home")
    return render(request, "core/no_company.html")


@company_required
def home(request):
    if kpis.has_sales(request.company):
        return _dashboard(request)
    return _getting_started(request)


def _dashboard(request):
    """Dashboard manajer: KPI periode terpilih, grafik omzet mingguan, ringkasan segmentasi terakhir."""
    company = request.company
    today = timezone.localdate()
    period = kpis.resolve_period(request.GET.get("periode", ""), today)
    data = kpis.dashboard(company, period, today)
    seg_run = (AnalysisRun.objects.for_company(company)
               .filter(kind=AnalysisRun.Kind.SEGMENTATION, status=AnalysisRun.Status.DONE).first())
    ctx = {"period": period, "periods": kpis.PERIODS, "chart": kpis.bar_chart(data["weekly"]),
           "seg_run": seg_run, **data}
    template = "analytics/_dashboard_body.html" if request.htmx else "analytics/dashboard.html"
    return render(request, template, ctx)


def _getting_started(request):
    """Belum ada penjualan: tampilkan langkah awal (state kosong dari prototipe)."""
    company = request.company
    steps = [
        {"title": "Isi daftar produk", "done": Product.objects.for_company(company).exists(),
         "url": reverse("master:list", args=["produk"]),
         "hint": "Impor dari file Excel produk Anda, atau tambah satu per satu di Master data."},
        {"title": "Catat stok awal", "done": StockBalance.objects.for_company(company).exists(),
         "url": reverse("inventory:opening"),
         "hint": "Jumlah barang yang ada di gudang saat mulai memakai ERP GACOR."},
        {"title": "Posting faktur penjualan pertama", "done": False, "url": reverse("sales:create"),
         "hint": "Dashboard terisi otomatis setelah ada penjualan. Undang tim di pengaturan perusahaan."},
    ]
    done = sum(s["done"] for s in steps)
    return render(request, "core/home.html",
                  {"steps": steps, "steps_done": done, "steps_pct": round(done / len(steps) * 100)})


@require_POST
@login_required
def switch_company(request, company_id: int):
    if not Membership.objects.filter(user=request.user, company_id=company_id).exists():
        raise Http404
    request.session[SESSION_KEY] = company_id
    return redirect("core:home")
