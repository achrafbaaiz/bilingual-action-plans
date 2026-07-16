from apps.accounts.permissions import Capability, user_has_capability


def application_context(request):
    active_navigation = _active_navigation(request)
    if not request.user.is_authenticated:
        return {
            "active_navigation": active_navigation,
            "can_create_actions": False,
            "can_run_imports": False,
            "unread_notification_count": 0,
        }
    return {
        "active_navigation": active_navigation,
        "can_create_actions": request.user.is_superuser
        or user_has_capability(
            request.user,
            Capability.CONTRIBUTE_ACTION_ITEMS,
        ),
        "can_run_imports": request.user.is_application_admin
        or user_has_capability(request.user, Capability.RUN_IMPORTS)
        or user_has_capability(
            request.user,
            Capability.MANAGE_ASSIGNED_DEPARTMENT,
        ),
        "unread_notification_count": request.user.notifications.filter(
            read_at__isnull=True,
        ).count(),
    }


def _active_navigation(request) -> str:
    match = getattr(request, "resolver_match", None)
    if match is None:
        return ""
    namespace = match.namespace or match.app_name
    if namespace == "actionplans":
        if match.url_name in {"approval-queue", "approval-review", "plan-review"}:
            return "approvals"
        if match.url_name == "audit-log":
            return "audit"
        if match.url_name == "notifications":
            return "notifications"
        return "actions"
    return {
        "dashboard": "dashboard",
        "imports": "imports",
        "reports": "reports",
        "admin": "admin",
    }.get(namespace, "")
