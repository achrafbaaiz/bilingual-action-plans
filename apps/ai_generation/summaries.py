"""AI-assisted report summary services."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.actionplans.models import PlanYear
from apps.ai_generation.prompts import PromptRequest, report_summary_prompt
from apps.ai_generation.providers import AIProvider, ProviderResponse
from apps.dashboard.metrics import (
    actions_by_status,
    completion_by_department,
    completion_by_year,
    late_or_blocked_actions,
)

ProviderCallable = Callable[[PromptRequest], dict[str, Any]]
SummaryProvider = AIProvider | ProviderCallable


@dataclass(frozen=True)
class DraftReportSummary:
    prompt_version: str
    language: str
    audience: str
    summary: str
    source_references: tuple[str, ...]
    uncertainties: tuple[str, ...]
    generated_at: str
    source_scope: dict[str, Any]


def generate_report_summary(
    *,
    actor,
    plan_year: PlanYear,
    language: str,
    audience: str,
    provider: SummaryProvider,
) -> DraftReportSummary:
    metrics_context = _metrics_context(plan_year=plan_year, actor=actor)
    prompt = report_summary_prompt(
        language=language,
        audience=audience,
        metrics_context=metrics_context,
    )
    response = _provider_payload(provider, prompt)
    _validate_summary_response(response)
    return DraftReportSummary(
        prompt_version=prompt.version,
        language=language,
        audience=audience,
        summary=response["summary"].strip(),
        source_references=tuple(response["source_references"]),
        uncertainties=tuple(response["uncertainties"]),
        generated_at=timezone.now().isoformat(),
        source_scope={"plan_year": plan_year.current_year},
    )


def _metrics_context(*, plan_year: PlanYear, actor) -> dict[str, Any]:
    return {
        "plan_year": plan_year.current_year,
        "completion_by_department": [
            {
                "department": metric.department.code,
                "action_count": metric.action_count,
                "average_completion": str(metric.average_completion),
            }
            for metric in completion_by_department(plan_year=plan_year, actor=actor)
        ],
        "completion_by_year": [
            {
                "calendar_year": metric.calendar_year,
                "plan_type": metric.plan_type,
                "action_count": metric.action_count,
                "average_completion": str(metric.average_completion),
            }
            for metric in completion_by_year(plan_year=plan_year, actor=actor)
        ],
        "actions_by_status": [
            {
                "status": metric.status,
                "plan_count": metric.plan_count,
                "action_count": metric.action_count,
            }
            for metric in actions_by_status(plan_year=plan_year, actor=actor)
        ],
        "late_or_blocked_count": len(
            late_or_blocked_actions(plan_year=plan_year, actor=actor),
        ),
    }


def _validate_summary_response(response: dict[str, Any]) -> None:
    if not isinstance(response, dict):
        raise ValidationError("Provider response must be an object.")
    for key in ["summary", "source_references", "uncertainties"]:
        if key not in response:
            raise ValidationError(f"Provider response is missing {key}.")
    if not str(response["summary"]).strip():
        raise ValidationError("Provider summary cannot be empty.")
    if len(str(response["summary"])) > 1200:
        raise ValidationError("Provider summary is too long.")
    if not isinstance(response["source_references"], list) or not isinstance(
        response["uncertainties"],
        list,
    ):
        raise ValidationError("Provider metadata must be lists.")


def _provider_payload(provider: SummaryProvider, prompt: PromptRequest) -> dict[str, Any]:
    if hasattr(provider, "generate"):
        response = provider.generate(prompt)
        if not isinstance(response, ProviderResponse):
            raise ValidationError("Provider returned an invalid response.")
        return response.payload
    return provider(prompt)
