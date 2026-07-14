from django.contrib import admin

from apps.ai_generation.models import AIGenerationProposal


@admin.register(AIGenerationProposal)
class AIGenerationProposalAdmin(admin.ModelAdmin):
    list_display = (
        "kind",
        "status",
        "prompt_version",
        "generated_by",
        "reviewed_by",
        "created_at",
        "reviewed_at",
    )
    list_filter = ("kind", "status", "prompt_version")
    search_fields = ("generated_by__username", "reviewed_by__username")
    readonly_fields = ("created_at", "updated_at", "reviewed_at")
