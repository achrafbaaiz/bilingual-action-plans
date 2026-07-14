"""Human review workflow for generated AI proposals."""

from typing import Any

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.ai_generation.models import AIGenerationProposal


def record_generated_proposal(
    *,
    actor,
    kind: str,
    prompt_version: str,
    generated_payload: dict[str, Any],
) -> AIGenerationProposal:
    if not getattr(actor, "is_authenticated", False):
        raise PermissionDenied("Authentication is required.")
    return AIGenerationProposal.objects.create(
        kind=kind,
        prompt_version=prompt_version,
        generated_by=actor,
        generated_payload=generated_payload,
    )


@transaction.atomic
def accept_generated_proposal(
    *,
    proposal: AIGenerationProposal,
    reviewer,
    accepted_payload: dict[str, Any],
) -> AIGenerationProposal:
    _require_pending(proposal)
    if not getattr(reviewer, "is_authenticated", False):
        raise PermissionDenied("Authentication is required.")
    if not accepted_payload:
        raise ValidationError("Accepted payload cannot be empty.")
    proposal.status = AIGenerationProposal.Status.ACCEPTED
    proposal.reviewed_by = reviewer
    proposal.accepted_payload = accepted_payload
    proposal.reviewed_at = timezone.now()
    proposal.save(
        update_fields=[
            "status",
            "reviewed_by",
            "accepted_payload",
            "reviewed_at",
            "updated_at",
        ]
    )
    return proposal


@transaction.atomic
def reject_generated_proposal(
    *,
    proposal: AIGenerationProposal,
    reviewer,
    reason: str,
) -> AIGenerationProposal:
    _require_pending(proposal)
    if not getattr(reviewer, "is_authenticated", False):
        raise PermissionDenied("Authentication is required.")
    if not reason.strip():
        raise ValidationError("Rejection reason is required.")
    proposal.status = AIGenerationProposal.Status.REJECTED
    proposal.reviewed_by = reviewer
    proposal.rejection_reason = reason.strip()
    proposal.reviewed_at = timezone.now()
    proposal.save(
        update_fields=[
            "status",
            "reviewed_by",
            "rejection_reason",
            "reviewed_at",
            "updated_at",
        ]
    )
    return proposal


def _require_pending(proposal: AIGenerationProposal) -> None:
    if proposal.status != AIGenerationProposal.Status.PENDING:
        raise ValidationError("Only pending proposals can be reviewed.")
