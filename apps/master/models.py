"""Master data: produk, kategori, pelanggan, supplier, gudang."""

from decimal import Decimal

from django.db import models

from apps.core.models import TenantModel

MONEY = {"max_digits": 18, "decimal_places": 2}
QTY = {"max_digits": 14, "decimal_places": 3}


class Category(TenantModel):
    name = models.CharField("nama", max_length=100)

    class Meta:
        verbose_name = "kategori"
        verbose_name_plural = "kategori"
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["company", "name"], name="unique_category_name")]

    def __str__(self) -> str:
        return self.name


class Product(TenantModel):
    sku = models.CharField("SKU", max_length=50)
    name = models.CharField("nama produk", max_length=200)
    category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.SET_NULL, verbose_name="kategori")
    unit = models.CharField("satuan", max_length=20, default="pcs")
    cost_price = models.DecimalField("harga pokok", default=Decimal("0"), **MONEY)
    sell_price = models.DecimalField("harga jual", default=Decimal("0"), **MONEY)
    min_stock = models.DecimalField("stok minimum", default=Decimal("0"), **QTY)
    is_active = models.BooleanField("aktif", default=True)

    class Meta:
        verbose_name = "produk"
        verbose_name_plural = "produk"
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["company", "sku"], name="unique_product_sku")]

    def __str__(self) -> str:
        return f"{self.name} ({self.sku})"


class Customer(TenantModel):
    code = models.CharField("kode", max_length=30)
    name = models.CharField("nama pelanggan", max_length=200)
    phone = models.CharField("telepon", max_length=30, blank=True)
    email = models.EmailField("email", blank=True)
    city = models.CharField("kota", max_length=100, blank=True)
    credit_limit = models.DecimalField("limit kredit", default=Decimal("0"), **MONEY)

    class Meta:
        verbose_name = "pelanggan"
        verbose_name_plural = "pelanggan"
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["company", "code"], name="unique_customer_code")]

    def __str__(self) -> str:
        return self.name


class Supplier(TenantModel):
    code = models.CharField("kode", max_length=30)
    name = models.CharField("nama supplier", max_length=200)
    phone = models.CharField("telepon", max_length=30, blank=True)
    email = models.EmailField("email", blank=True)
    payment_terms_days = models.PositiveSmallIntegerField("termin bayar (hari)", default=30)

    class Meta:
        verbose_name = "supplier"
        verbose_name_plural = "supplier"
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["company", "code"], name="unique_supplier_code")]

    def __str__(self) -> str:
        return self.name


class Warehouse(TenantModel):
    code = models.CharField("kode", max_length=30)
    name = models.CharField("nama gudang", max_length=100)
    address = models.TextField("alamat", blank=True)

    class Meta:
        verbose_name = "gudang"
        verbose_name_plural = "gudang"
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["company", "code"], name="unique_warehouse_code")]

    def __str__(self) -> str:
        return self.name
