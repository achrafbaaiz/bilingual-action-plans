from typing import Any

from django.core.exceptions import PermissionDenied
from django.db.models import Model, QuerySet
from django.utils.translation import gettext_lazy as _


def has_cross_department_access(user: Any) -> bool:
    if not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "is_superuser", False):
        return True
    role = getattr(user, "role", None)
    role_type = getattr(user, "Role", None)
    return bool(role_type and role == role_type.ADMIN)


def user_department(user: Any):
    if not getattr(user, "is_authenticated", False):
        return None
    department = getattr(user, "department", None)
    if department is None or not getattr(department, "active", False):
        return None
    return department


def scope_queryset_to_user(
    queryset: QuerySet,
    user: Any,
    *,
    department_field: str = "department",
) -> QuerySet:
    if has_cross_department_access(user):
        return queryset

    department = user_department(user)
    if department is None:
        return queryset.none()

    if department_field in {"id", "pk"}:
        return queryset.filter(**{department_field: department.pk})

    return queryset.filter(**{department_field: department})


def user_can_access_department(user: Any, department: Model | None) -> bool:
    if department is None:
        return False
    if has_cross_department_access(user):
        return True
    return department == user_department(user)


def user_can_access_object(
    user: Any,
    obj: Any,
    *,
    department_attr: str = "department",
) -> bool:
    return user_can_access_department(user, getattr(obj, department_attr, None))


def require_department_access(user: Any, department: Model | None) -> None:
    if not user_can_access_department(user, department):
        raise PermissionDenied(
            _("You do not have access to this department."),
        )
