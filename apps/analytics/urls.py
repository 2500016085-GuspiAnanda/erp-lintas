from django.urls import path

from . import views

app_name = "analytics"

urlpatterns = [
    path("segmentasi/", views.segmentation, name="segmentation"),
    path("segmentasi/jalankan/", views.run_segmentation, name="run_segmentation"),
    path("segmentasi/<int:pk>/ekspor/", views.export_segments, name="export_segments"),
]
