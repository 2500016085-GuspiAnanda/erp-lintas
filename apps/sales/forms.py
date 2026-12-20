from datetime import timedelta

from django import forms
from django.forms import BaseInlineFormSet, inlineformset_factory
from django.utils import timezone

from apps.master.forms import TenantModelForm
from apps.master.models import Product

from .models import CustomerPayment, SalesInvoice, SalesInvoiceLine


class InvoiceForm(TenantModelForm):
    class Meta:
        model = SalesInvoice
        fields = ("customer", "date", "warehouse", "due_date", "notes")
        widgets = {"date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
                   "due_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance.pk:
            today = timezone.localdate()
            self.initial.setdefault("date", today)
            self.initial.setdefault("due_date", today + timedelta(days=30))
            warehouses = self.fields["warehouse"].queryset
            if warehouses.count() == 1:
                self.initial.setdefault("warehouse", warehouses.first())

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("date") and cleaned.get("due_date") and cleaned["due_date"] < cleaned["date"]:
            self.add_error("due_date", "Jatuh tempo tidak boleh sebelum tanggal faktur.")
        return cleaned


class LineForm(forms.ModelForm):
    class Meta:
        model = SalesInvoiceLine
        fields = ("product", "qty", "unit_price", "discount_pct")

    def __init__(self, *args, company=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["product"].queryset = Product.objects.for_company(company).filter(is_active=True)
        self.fields["unit_price"].required = False
        self.fields["unit_price"].help_text = "Kosongkan untuk memakai harga jual produk."
        self.fields["discount_pct"].required = False

    def has_changed(self):
        # Baris baru tanpa produk dianggap kosong, walau diskon punya nilai bawaan 0.
        if not self.instance.pk and not self.data.get(self.add_prefix("product")):
            return False
        return super().has_changed()

    def clean(self):
        cleaned = super().clean()
        product = cleaned.get("product")
        if product and cleaned.get("unit_price") in (None, ""):
            cleaned["unit_price"] = product.sell_price
        if cleaned.get("discount_pct") in (None, ""):
            cleaned["discount_pct"] = 0
        if cleaned.get("qty") is not None and cleaned["qty"] <= 0:
            self.add_error("qty", "Qty harus lebih dari 0.")
        return cleaned


class BaseLineFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        filled = [f for f in self.forms if f.cleaned_data and not f.cleaned_data.get("DELETE")]
        if not filled:
            raise forms.ValidationError("Isi minimal satu baris produk.")


LineFormSet = inlineformset_factory(
    SalesInvoice, SalesInvoiceLine, form=LineForm, formset=BaseLineFormSet, extra=5, can_delete=True,
)


class PaymentForm(forms.ModelForm):
    class Meta:
        model = CustomerPayment
        fields = ("amount", "date", "method")
        widgets = {"date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}
