from django.urls import path

from apps.actionplans import views


app_name = "actionplans"

urlpatterns = [
    path("", views.action_list, name="action-list"),
    path("new/", views.action_create, name="action-create"),
    path("<int:pk>/", views.action_detail, name="action-detail"),
    path("<int:pk>/edit/", views.action_edit, name="action-edit"),
    path("<int:pk>/request-approval/", views.request_approval, name="request-approval"),
    path("plans/<int:pk>/submit/", views.submit_action_plan, name="plan-submit"),
    path("plans/<int:pk>/review/", views.review_action_plan, name="plan-review"),
    path("approvals/", views.approval_queue, name="approval-queue"),
    path("approvals/<int:pk>/review/", views.review_approval, name="approval-review"),
    path("audit/", views.audit_log, name="audit-log"),
    path("notifications/", views.notifications, name="notifications"),
]
