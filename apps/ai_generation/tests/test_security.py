import logging

from django.test import SimpleTestCase, override_settings

from apps.ai_generation.logging import REDACTED, RedactAISecretsFilter, redact_sensitive_data
from apps.ai_generation.providers import (
    AIProviderConfigurationError,
    DisabledAIProvider,
    get_ai_provider,
)


class AIGenerationSecurityTests(SimpleTestCase):
    @override_settings(AI_GENERATION_PROVIDER="disabled", AI_PROVIDER_API_KEY="")
    def test_ai_provider_defaults_to_disabled_without_api_key(self):
        self.assertIsInstance(get_ai_provider(), DisabledAIProvider)

    @override_settings(AI_GENERATION_PROVIDER="future-provider", AI_PROVIDER_API_KEY="")
    def test_enabled_ai_provider_requires_environment_api_key(self):
        with self.assertRaises(AIProviderConfigurationError):
            get_ai_provider()

    def test_redacts_sensitive_prompt_and_credentials(self):
        data = {
            "prompt": "raw user prompt",
            "headers": {"Authorization": "Bearer secret"},
            "nested": [{"api_key": "secret-key"}, {"safe": "value"}],
        }

        redacted = redact_sensitive_data(data)

        self.assertEqual(redacted["prompt"], REDACTED)
        self.assertEqual(redacted["headers"]["Authorization"], REDACTED)
        self.assertEqual(redacted["nested"][0]["api_key"], REDACTED)
        self.assertEqual(redacted["nested"][1]["safe"], "value")

    def test_logging_filter_redacts_dict_arguments(self):
        record = logging.LogRecord(
            "apps.ai_generation",
            logging.INFO,
            __file__,
            1,
            "provider payload %s",
            ({"token": "secret", "status": "ok"},),
            None,
        )

        RedactAISecretsFilter().filter(record)

        self.assertEqual(record.args["token"], REDACTED)
        self.assertEqual(record.args["status"], "ok")
