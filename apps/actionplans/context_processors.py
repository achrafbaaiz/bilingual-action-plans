def application_context(request):
    active_navigation = _active_navigation(request)
    if not request.user.is_authenticated:
        return {
            "active_navigation": active_navigation,
            "unread_notification_count": 0,
        }
    return {
        "active_navigation": active_navigation,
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
