from django import forms

from .models import Category, Customer, Product, Supplier, Warehouse


class TenantModelForm(forms.ModelForm):
    """Form yang tahu perusahaan aktif: pilihan relasi dibatasi ke perusahaan itu
    dan kode unik dicek per perusahaan."""

    unique_field: str | None = None

    def __init__(self, *args, company, **kwargs):
        self.company = company
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            qs = getattr(field, "queryset", None)
            if qs is not None and hasattr(qs.model, "company"):
                field.queryset = qs.filter(company=company)

    def clean(self):
        cleaned = super().clean()
        if self.unique_field and cleaned.get(self.unique_field):
            others = self._meta.model.objects.for_company(self.company).filter(
                **{self.unique_field: cleaned[self.unique_field]}
            )
            if self.instance.pk:
                others = others.exclude(pk=self.instance.pk)
            if others.exists():
                self.add_error(self.unique_field, "Sudah dipakai di perusahaan ini.")
        return cleaned


class ProductForm(TenantModelForm):
    unique_field = "sku"

    class Meta:
        model = Product
        fields = ("sku", "name", "category", "unit", "cost_price", "sell_price", "min_stock", "is_active")


class CategoryForm(TenantModelForm):
    unique_field = "name"

    class Meta:
        model = Category
        fields = ("name",)


class CustomerForm(TenantModelForm):
    unique_field = "code"

    class Meta:
        model = Customer
        fields = ("code", "name", "phone", "email", "city", "credit_limit")


class SupplierForm(TenantModelForm):
    unique_field = "code"

    class Meta:
        model = Supplier
        fields = ("code", "name", "phone", "email", "payment_terms_days")


class WarehouseForm(TenantModelForm):
    unique_field = "code"

    class Meta:
        model = Warehouse
        fields = ("code", "name", "address")
        widgets = {"address": forms.Textarea(attrs={"rows": 2})}
