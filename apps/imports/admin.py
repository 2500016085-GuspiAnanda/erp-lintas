from django.contrib import admin

from .models import ImportJob


@admin.register(ImportJob)
class ImportJobAdmin(admin.ModelAdmin):
    list_display = ("created_at", "company", "target", "original_name", "status", "valid_rows", "total_rows")
    list_filter = ("status", "target")
