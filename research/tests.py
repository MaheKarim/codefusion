from __future__ import annotations

from pathlib import Path

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from research.models import Finding, ResearchSession, ToolCallLog
from research.services.agent import extract_queries


SAMPLE_REPO = Path(__file__).resolve().parent.parent / "sample_repos" / "task_service"


@override_settings(MAX_TOOL_ITERATIONS=18, LLM_API_KEY="", LLM_MODEL="")
class ResearchAgentApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_create_research_session_persists_findings_and_tool_calls(self):
        response = self.client.post(
            "/api/research-sessions/",
            {
                "local_path": str(SAMPLE_REPO),
                "question": "Where is retry backoff implemented and what strategies are supported?",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        payload = response.json()
        self.assertEqual(payload["status"], ResearchSession.Status.COMPLETED)
        self.assertIn("app/retry.py", payload["final_answer"])
        self.assertGreaterEqual(len(payload["findings"]), 1)
        self.assertGreaterEqual(len(payload["tool_calls"]), 5)

        session = ResearchSession.objects.get(id=payload["id"])
        self.assertEqual(session.findings.count(), len(payload["findings"]))
        self.assertTrue(Finding.objects.filter(session=session, file_path="app/retry.py").exists())
        self.assertTrue(ToolCallLog.objects.filter(session=session, tool_name="search_code").exists())

    def test_session_list_can_filter_by_repository(self):
        first = self.client.post(
            "/api/research-sessions/",
            {"local_path": str(SAMPLE_REPO), "question": "Where is retry configured?"},
            format="json",
        ).json()

        response = self.client.get("/api/research-sessions/", {"repo": first["repository"]["source"]})

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(len(payload), 1)
        self.assertEqual(payload[0]["id"], first["id"])

    def test_extract_queries_expands_backend_domain_terms(self):
        queries = extract_queries("Where is retry backoff implemented?")

        self.assertIn("retry", queries)
        self.assertIn("backoff", queries)
        self.assertIn("retries", queries)
