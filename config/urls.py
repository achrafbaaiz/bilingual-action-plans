"""URL configuration for the yearly action plans project."""

from django.contrib import admin
from django.urls import include, path


urlpatterns = [
    path("", include("apps.dashboard.urls")),
    path("actions/", include("apps.actionplans.urls")),
    path("imports/", include("apps.imports.urls")),
    path("accounts/", include("apps.accounts.urls")),
    path("reports/", include("apps.reports.urls")),
    path("admin/", admin.site.urls),
    path("i18n/", include("django.conf.urls.i18n")),
]
