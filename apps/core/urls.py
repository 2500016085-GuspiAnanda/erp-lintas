from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("daftar/", views.signup, name="signup"),
    path("perusahaan/baru/", views.create_company, name="create_company"),
    path("perusahaan/kosong/", views.no_company, name="no_company"),
    path("perusahaan/<int:company_id>/aktifkan/", views.switch_company, name="switch_company"),
]
