from django.contrib import admin

from .models import AuditLog, Company, Membership


class MembershipInline(admin.TabularInline):
    model = Membership
    extra = 0


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("name", "npwp", "currency", "created_at")
    search_fields = ("name", "npwp")
    inlines = [MembershipInline]


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "company", "user", "action", "object_type", "object_id")
    list_filter = ("action", "object_type")
