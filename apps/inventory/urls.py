from django.urls import path

from . import views

app_name = "inventory"

urlpatterns = [
    path("", views.stock_list, name="list"),
    path("mutasi/", views.movement_list, name="movements"),
    path("stok-awal/", views.opening_stock, name="opening"),
]
