from django.urls import path

from . import views

app_name = "master"

urlpatterns = [
    path("<slug:slug>/", views.entity_list, name="list"),
    path("<slug:slug>/baru/", views.entity_form, name="create"),
    path("<slug:slug>/<int:pk>/", views.entity_form, name="edit"),
]
