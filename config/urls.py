from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("akun/", include("django.contrib.auth.urls")),
    path("master/", include("apps.master.urls")),
    path("impor/", include("apps.imports.urls")),
    path("penjualan/", include("apps.sales.urls")),
    path("stok/", include("apps.inventory.urls")),
    path("jurnal/", include("apps.accounting.urls")),
    path("analitik/", include("apps.analytics.urls")),
    path("", include("apps.core.urls")),
]
