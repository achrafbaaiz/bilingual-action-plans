from django.core.exceptions import PermissionDenied, ValidationError
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import User
from apps.accounts.permissions import Capability, user_has_capability
from apps.departments.models import Department
from apps.departments.permissions import user_can_access_department


def user_can_manage_department(user: User, department: Department | None) -> bool:
    if user_has_capability(user, Capability.MANAGE_ALL_DEPARTMENTS):
        return True
    if not user_has_capability(user, Capability.MANAGE_ASSIGNED_DEPARTMENT):
        return False
    return user_can_access_department(user, department)


def user_can_review_department_plans(
    user: User,
    department: Department | None,
) -> bool:
    if user_has_capability(user, Capability.MANAGE_ACTION_PLANS):
        return True
    if (
        user.role == User.Role.DIRECTION_MANAGER
        and user.department
        and user.department.code == Department.Code.GENERAL_SECRETARIAT
    ):
        return True
    if not user_has_capability(user, Capability.REVIEW_ASSIGNED_PLANS):
        return False
    return user_can_access_department(user, department)


def require_department_manager_access(
    user: User,
    department: Department | None,
) -> None:
    if not user_can_manage_department(user, department):
        raise PermissionDenied(
            _("You cannot manage this department."),
        )


def validate_user_access_update(
    *,
    actor: User,
    target: User,
    role: str,
    department: Department | None,
) -> None:
    if actor == target:
        if role != target.role:
            raise ValidationError(
                {"role": _("You cannot change your own role.")},
            )
        if department != target.department:
            raise ValidationError(
                {"department": _("You cannot change your own department.")},
            )

    if not user_has_capability(actor, Capability.MANAGE_USERS):
        raise PermissionDenied(
            _("You cannot manage user access."),
        )
