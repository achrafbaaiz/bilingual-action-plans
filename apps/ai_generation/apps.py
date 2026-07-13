from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class AiGenerationConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.ai_generation"
    verbose_name = _("AI generation")
