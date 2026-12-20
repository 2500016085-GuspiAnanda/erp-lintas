from django.urls import path

from . import views

app_name = "imports"

urlpatterns = [
    path("", views.upload, name="upload"),
    path("<int:pk>/kolom/", views.mapping, name="mapping"),
    path("<int:pk>/periksa/", views.review, name="review"),
    path("<int:pk>/simpan/", views.commit, name="commit"),
]
