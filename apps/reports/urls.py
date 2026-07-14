from django.urls import path

from . import views


app_name = "reports"
urlpatterns = [
    path("action-plans.xlsx", views.action_plans_excel, name="action-plans-excel"),
]
