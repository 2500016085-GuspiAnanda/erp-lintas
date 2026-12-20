"""Aturan impor per jenis data: kolom yang dikenali, validasi, dan cara menyimpan.

Impor bersifat upsert: baris dengan SKU/kode yang sudah ada akan memperbarui
data lama, sisanya dibuat baru.
"""

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from apps.master.models import Category, Customer, Product


class RowError(ValueError):
    pass


def parse_number(raw: str) -> Decimal:
    """Membaca angka gaya Indonesia maupun Excel: 65.000, 1.234,50, Rp 12.500, 65000.0"""
    text = re.sub(r"(?i)rp|\s", "", str(raw))
    if text == "":
        raise RowError("kosong")
    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "." in text and re.fullmatch(r"-?\d{1,3}(\.\d{3})+", text):
        text = text.replace(".", "")
    elif "," in text:
        text = text.replace(",", "") if re.fullmatch(r"-?\d{1,3}(,\d{3})+", text) else text.replace(",", ".")
    try:
        return Decimal(text)
    except InvalidOperation:
        raise RowError(f"\"{raw}\" bukan angka")


@dataclass(frozen=True)
class Field:
    key: str
    label: str
    required: bool = False
    kind: str = "text"  # text | number
    aliases: tuple[str, ...] = ()


@dataclass(frozen=True)
class Importer:
    target: str
    title: str
    key_field: str
    fields: tuple[Field, ...]
    model: type
    extra: dict = field(default_factory=dict)

    def guess_mapping(self, columns: list[str]) -> dict[str, str]:
        """Tebak kolom Excel mana yang cocok untuk tiap field."""
        def norm(s):
            return re.sub(r"[^a-z0-9]", "", s.lower())

        mapping = {}
        for f in self.fields:
            names = {norm(f.key), norm(f.label), *(norm(a) for a in f.aliases)}
            for col in columns:
                if norm(col) in names and col not in mapping.values():
                    mapping[f.key] = col
                    break
        return mapping

    def clean_row(self, raw: dict[str, str]) -> dict:
        data, problems = {}, []
        for f in self.fields:
            value = (raw.get(f.key) or "").strip()
            if not value:
                if f.required:
                    problems.append(f"{f.label} kosong")
                continue
            if f.kind == "number":
                try:
                    data[f.key] = parse_number(value)
                except RowError as e:
                    problems.append(f"{f.label}: {e}")
            else:
                data[f.key] = value
        if problems:
            raise RowError("; ".join(problems))
        return data

    def save_row(self, company, user, data: dict) -> bool:
        """Simpan satu baris. Mengembalikan True jika data baru dibuat."""
        data = dict(data)
        if self.model is Product and "category" in data:
            data["category"], _ = Category.objects.get_or_create(company=company, name=data["category"])
        key = data.pop(self.key_field)
        _, created = self.model.objects.update_or_create(
            company=company, **{self.key_field: key},
            defaults=data, create_defaults={**data, "created_by": user},
        )
        return created


IMPORTERS = {
    i.target: i
    for i in [
        Importer(
            "products", "Produk", "sku",
            (
                Field("sku", "SKU", True, aliases=("kode", "kode barang", "kode produk", "item code")),
                Field("name", "Nama produk", True, aliases=("nama", "nama barang", "produk", "item")),
                Field("category", "Kategori", aliases=("kategori", "category", "jenis")),
                Field("unit", "Satuan", aliases=("satuan", "unit", "uom")),
                Field("cost_price", "Harga pokok", kind="number", aliases=("hpp", "harga beli", "modal", "cost")),
                Field("sell_price", "Harga jual", kind="number", aliases=("harga", "harga satuan", "price")),
                Field("min_stock", "Stok minimum", kind="number", aliases=("stok min", "minimum", "min stok")),
            ),
            Product,
        ),
        Importer(
            "customers", "Pelanggan", "code",
            (
                Field("code", "Kode", True, aliases=("kode pelanggan", "kode customer", "id pelanggan")),
                Field("name", "Nama pelanggan", True, aliases=("nama", "nama customer", "customer", "pelanggan")),
                Field("phone", "Telepon", aliases=("telp", "hp", "no hp", "whatsapp", "wa")),
                Field("email", "Email", aliases=("e-mail",)),
                Field("city", "Kota", aliases=("kota", "city")),
                Field("credit_limit", "Limit kredit", kind="number", aliases=("limit", "plafon")),
            ),
            Customer,
        ),
    ]
}
