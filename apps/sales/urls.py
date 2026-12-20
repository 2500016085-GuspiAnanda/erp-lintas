from django.urls import path

from . import views

app_name = "sales"

urlpatterns = [
    path("", views.invoice_list, name="list"),
    path("baru/", views.invoice_form, name="create"),
    path("<int:pk>/", views.invoice_detail, name="detail"),
    path("<int:pk>/ubah/", views.invoice_form, name="edit"),
    path("<int:pk>/posting/", views.invoice_post, name="post"),
    path("<int:pk>/bayar/", views.invoice_payment, name="payment"),
]
