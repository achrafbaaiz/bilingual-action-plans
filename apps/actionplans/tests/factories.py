from django.contrib.auth import get_user_model

from apps.actionplans.models import ActionItem, ActionPlan, Indicator, PlanYear
from apps.departments.models import Department


def department(code=Department.Code.GENERAL, **kwargs):
    defaults = {
        "name_fr": f"Direction {code}",
        "name_ar": f"مديرية {code}",
    }
    defaults.update(kwargs)
    return Department.objects.create(code=code, **defaults)


def user(username="user", role=None, department=None, **kwargs):
    if role is None:
        role = get_user_model().Role.CONTRIBUTOR
    return get_user_model().objects.create_user(
        username=username,
        password="password",
        role=role,
        department=department,
        **kwargs,
    )


def plan_year(current_year=2026, **kwargs):
    return PlanYear.objects.create(current_year=current_year, **kwargs)


def action_plan(plan_year, department, plan_type=ActionPlan.PlanType.ADVANCEMENT, **kwargs):
    return ActionPlan.objects.create(
        plan_year=plan_year,
        department=department,
        plan_type=plan_type,
        **kwargs,
    )


def action_item(action_plan, order=1, objective="Objective", measure="Measure", **kwargs):
    return ActionItem.objects.create(
        action_plan=action_plan,
        order=order,
        objective=objective,
        measure=measure,
        **kwargs,
    )


def indicator(action_item, label="Completion", **kwargs):
    defaults = {"target_value": 100}
    defaults.update(kwargs)
    return Indicator.objects.create(action_item=action_item, label=label, **defaults)
