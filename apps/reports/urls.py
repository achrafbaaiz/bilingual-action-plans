from django.urls import path

from . import views


app_name = "reports"
urlpatterns = [
    path("", views.index, name="index"),
    path("action-plans/print/", views.printable_action_plans, name="action-plans-print"),
    path("action-plans.xlsx", views.action_plans_excel, name="action-plans-excel"),
    path("action-plans.pdf", views.action_plans_pdf_view, name="action-plans-pdf"),
    path(
        "action-plans-bilingual.txt",
        views.bilingual_action_plans_text,
        name="action-plans-bilingual",
    ),
]
