from django import forms
from django.utils import timezone

from apps.master.models import Product, Warehouse


class OpeningStockForm(forms.Form):
    product = forms.ModelChoiceField(Product.objects.none(), label="Produk")
    warehouse = forms.ModelChoiceField(Warehouse.objects.none(), label="Gudang")
    qty = forms.DecimalField(label="Qty", min_value=0.001, max_digits=14, decimal_places=3)
    unit_cost = forms.DecimalField(label="Harga pokok per unit", min_value=0, max_digits=16, decimal_places=2,
                                   required=False, help_text="Kosongkan untuk memakai harga pokok di data produk.")
    date = forms.DateField(label="Tanggal", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))

    def __init__(self, *args, company=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["product"].queryset = Product.objects.for_company(company).filter(is_active=True)
        warehouses = Warehouse.objects.for_company(company)
        self.fields["warehouse"].queryset = warehouses
        self.initial.setdefault("date", timezone.localdate())
        if warehouses.count() == 1:
            self.initial.setdefault("warehouse", warehouses.first())

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("product") and cleaned.get("unit_cost") is None:
            cleaned["unit_cost"] = cleaned["product"].cost_price
        return cleaned
