from django.urls import path

from . import views

app_name = "accounting"

urlpatterns = [
    path("", views.journal_list, name="journal"),
    path("neraca-saldo/", views.trial_balance, name="trial_balance"),
]
