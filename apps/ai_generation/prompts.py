"""Provider-neutral prompt templates for AI-assisted generation."""

from dataclasses import dataclass
from typing import Any, Literal

PromptKind = Literal["action_plan_draft", "report_summary"]
PROMPT_VERSION = "2026.07.v1"


@dataclass(frozen=True)
class PromptRequest:
    version: str
    kind: PromptKind
    language: str
    system: str
    user: str
    output_schema: dict[str, Any]

    def as_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "kind": self.kind,
            "language": self.language,
            "messages": [
                {"role": "system", "content": self.system},
                {"role": "user", "content": self.user},
            ],
            "output_schema": self.output_schema,
        }


def action_plan_draft_prompt(
    *,
    language: str,
    department: str,
    year: int,
    source_context: list[dict[str, Any]],
) -> PromptRequest:
    return PromptRequest(
        version=PROMPT_VERSION,
        kind="action_plan_draft",
        language=language,
        system=_system_prompt(language),
        user=(
            f"Department: {department}\n"
            f"Planning year: {year}\n"
            f"Source context: {source_context}\n"
            "Create editable draft action items grounded only in the source context."
        ),
        output_schema={
            "type": "object",
            "required": ["items", "uncertainties", "source_references"],
            "properties": {
                "items": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["objective", "measure", "rationale"],
                        "properties": {
                            "objective": {"type": "string"},
                            "measure": {"type": "string"},
                            "rationale": {"type": "string"},
                        },
                    },
                },
                "uncertainties": {"type": "array", "items": {"type": "string"}},
                "source_references": {"type": "array", "items": {"type": "string"}},
            },
        },
    )


def report_summary_prompt(
    *,
    language: str,
    audience: str,
    metrics_context: dict[str, Any],
) -> PromptRequest:
    return PromptRequest(
        version=PROMPT_VERSION,
        kind="report_summary",
        language=language,
        system=_system_prompt(language),
        user=(
            f"Audience: {audience}\n"
            f"Metrics context: {metrics_context}\n"
            "Write a concise draft summary. Every quantitative claim must come "
            "from the metrics context."
        ),
        output_schema={
            "type": "object",
            "required": ["summary", "source_references", "uncertainties"],
            "properties": {
                "summary": {"type": "string", "maxLength": 1200},
                "source_references": {"type": "array", "items": {"type": "string"}},
                "uncertainties": {"type": "array", "items": {"type": "string"}},
            },
        },
    )


def _system_prompt(language: str) -> str:
    return (
        "You assist with bilingual public-sector action planning. "
        f"Respond in {language}. "
        "Use only supplied source data. Do not invent facts, metrics, approvals, "
        "workflow states, dates, departments, or source references. "
        "If required information is missing, report it as uncertainty."
    )
