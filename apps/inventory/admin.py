from django.contrib import admin

from .models import StockBalance, StockMovement


@admin.register(StockBalance)
class StockBalanceAdmin(admin.ModelAdmin):
    list_display = ("company", "product", "warehouse", "qty_on_hand", "avg_cost")


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ("date", "company", "product", "warehouse", "qty_in", "qty_out", "unit_cost", "source_type")
    list_filter = ("source_type",)
