from django.urls import path

from apps.imports import views


app_name = "imports"

urlpatterns = [
    path("", views.workbook_import, name="workbook-import"),
]
