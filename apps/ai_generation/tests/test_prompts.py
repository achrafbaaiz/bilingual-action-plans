from django.test import SimpleTestCase

from apps.ai_generation.prompts import (
    PROMPT_VERSION,
    action_plan_draft_prompt,
    report_summary_prompt,
)


class PromptTemplateTests(SimpleTestCase):
    def test_action_plan_draft_prompt_is_bounded_and_parseable(self):
        prompt = action_plan_draft_prompt(
            language="fr",
            department="Direction generale",
            year=2027,
            source_context=[{"objective": "Finish project", "progress_rate": 50}],
        ).as_dict()

        self.assertEqual(prompt["version"], PROMPT_VERSION)
        self.assertEqual(prompt["kind"], "action_plan_draft")
        self.assertEqual(prompt["language"], "fr")
        self.assertIn("Do not invent facts", prompt["messages"][0]["content"])
        self.assertIn("Direction generale", prompt["messages"][1]["content"])
        self.assertEqual(
            prompt["output_schema"]["required"],
            ["items", "uncertainties", "source_references"],
        )

    def test_report_summary_prompt_requires_grounded_references(self):
        prompt = report_summary_prompt(
            language="ar",
            audience="administrator",
            metrics_context={"completion": 75, "source": "dashboard"},
        ).as_dict()

        self.assertEqual(prompt["kind"], "report_summary")
        self.assertIn("Respond in ar", prompt["messages"][0]["content"])
        self.assertIn("Every quantitative claim", prompt["messages"][1]["content"])
        self.assertIn("source_references", prompt["output_schema"]["required"])
        self.assertIn("uncertainties", prompt["output_schema"]["required"])
