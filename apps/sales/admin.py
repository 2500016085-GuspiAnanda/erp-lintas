from django.contrib import admin

from .models import CustomerPayment, SalesInvoice, SalesInvoiceLine


class LineInline(admin.TabularInline):
    model = SalesInvoiceLine
    extra = 0


@admin.register(SalesInvoice)
class SalesInvoiceAdmin(admin.ModelAdmin):
    list_display = ("number", "date", "company", "customer", "status", "total", "paid_amount")
    list_filter = ("status",)
    inlines = [LineInline]


admin.site.register(CustomerPayment)
