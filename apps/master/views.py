"""Daftar, tambah, dan ubah master data.

Kelima jenis master data memakai view yang sama; perbedaannya dicatat di
`ENTITIES`. Semua query lewat `for_company()` sehingga data perusahaan lain
tidak pernah terbaca.
"""

from dataclasses import dataclass

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from apps.core.permissions import can_access, company_required

from . import forms, models


@dataclass(frozen=True)
class Entity:
    slug: str
    title: str
    model: type
    form: type
    columns: tuple[tuple[str, str], ...]  # (atribut, judul kolom)
    search: tuple[str, ...]
    import_target: str | None = None


ENTITIES = {
    e.slug: e
    for e in [
        Entity("produk", "Produk", models.Product, forms.ProductForm,
               (("sku", "SKU"), ("name", "Nama"), ("category", "Kategori"), ("unit", "Satuan"),
                ("sell_price", "Harga jual"), ("min_stock", "Stok minimum")),
               ("sku", "name"), import_target="products"),
        Entity("kategori", "Kategori", models.Category, forms.CategoryForm, (("name", "Nama"),), ("name",)),
        Entity("pelanggan", "Pelanggan", models.Customer, forms.CustomerForm,
               (("code", "Kode"), ("name", "Nama"), ("phone", "Telepon"), ("city", "Kota"),
                ("credit_limit", "Limit kredit")),
               ("code", "name", "phone", "city"), import_target="customers"),
        Entity("supplier", "Supplier", models.Supplier, forms.SupplierForm,
               (("code", "Kode"), ("name", "Nama"), ("phone", "Telepon"), ("payment_terms_days", "Termin (hari)")),
               ("code", "name")),
        Entity("gudang", "Gudang", models.Warehouse, forms.WarehouseForm,
               (("code", "Kode"), ("name", "Nama"), ("address", "Alamat")), ("code", "name")),
    ]
}


def _entity(slug: str) -> Entity:
    try:
        return ENTITIES[slug]
    except KeyError:
        raise Http404


def _can_edit(request) -> bool:
    return can_access(request.membership, "transactions")


@company_required
def entity_list(request, slug):
    entity = _entity(slug)
    qs = entity.model.objects.for_company(request.company)
    q = request.GET.get("q", "").strip()
    if q:
        cond = Q()
        for f in entity.search:
            cond |= Q(**{f"{f}__icontains": q})
        qs = qs.filter(cond)
    page = Paginator(qs, 25).get_page(request.GET.get("page"))
    rows = [[getattr(obj, attr) for attr, _ in entity.columns] for obj in page]
    ctx = {"entity": entity, "page": page, "rows": zip(page, rows), "q": q, "can_edit": _can_edit(request),
           "entities": ENTITIES.values()}
    template = "master/_table.html" if request.htmx else "master/list.html"
    return render(request, template, ctx)


@company_required
def entity_form(request, slug, pk=None):
    entity = _entity(slug)
    if not _can_edit(request):
        raise PermissionDenied("Peran Anda hanya bisa melihat master data.")
    instance = get_object_or_404(entity.model.objects.for_company(request.company), pk=pk) if pk else None
    form = entity.form(request.POST or None, instance=instance, company=request.company)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        obj.company = request.company
        if not obj.pk:
            obj.created_by = request.user
        obj.save()
        messages.success(request, f"{entity.title} \"{obj}\" disimpan.")
        return redirect("master:list", slug=slug)
    return render(request, "master/form.html", {"entity": entity, "form": form, "object": instance})
