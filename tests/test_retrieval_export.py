from __future__ import annotations

import json
import unittest
from pathlib import Path

from vcare_app.adapters import HashEmbeddingAdapter, HybridLLMProvider, MockLLMProvider
from vcare_app.repositories import InMemoryRepository
from vcare_app.seed import build_seed_state
from vcare_app.services.export import ExportService
from vcare_app.services.retrieval import RetrievalService
from vcare_app.services.sessions import SessionService

ROOT = Path(__file__).resolve().parents[1]


class RetrievalExportTests(unittest.TestCase):
    def setUp(self) -> None:
        state = build_seed_state(
            repository_mode="memory",
            prompt_version="test-prompt",
            evaluator_model_id="mock-evaluator",
            writer_model_id="mock-writer",
            app_version="test",
            app_root=ROOT,
            embedding_adapter=HashEmbeddingAdapter(),
        )
        self.repository = InMemoryRepository(state)
        llm_provider = HybridLLMProvider(primary=None, fallback=MockLLMProvider())
        self.retrieval = RetrievalService(self.repository, HashEmbeddingAdapter(), default_limit=2)
        self.service = SessionService(self.repository, llm_provider, self.retrieval, "test-prompt")
        self.exports = ExportService(self.repository)

    def test_retrieval_prioritises_iv_oral_guidance(self) -> None:
        session = self.repository.get_session("session-arun-1")
        case = self.repository.get_case(session.case_id)
        node = case.nodes[2]
        results, event = self.retrieval.retrieve(
            session_id=session.id,
            node=node,
            learner_text="The patient is stable, taking oral intake, and I am deciding whether to continue IV therapy.",
        )
        self.assertGreater(len(results), 0)
        self.assertEqual(results[0].title, "IV-to-oral and duration principles")
        self.assertEqual(event.hit_count, len(results))

    def test_export_is_deidentified_and_contains_audit_events(self) -> None:
        user = self.repository.get_user_by_id("user-trainee-arun")
        self.service.submit_learner_turn(
            user,
            "session-arun-1",
            "This is ward CAP, so I would keep the regimen proportionate and review it at 48 hours.",
        )
        payload = self.exports.export_bundle()
        raw = json.dumps(payload)
        self.assertNotIn("arun@vcare.local", raw)
        self.assertNotIn("Dr Arun Tan", raw)
        self.assertGreater(len(payload["evaluation_events"]), 0)
        self.assertGreater(len(payload["retrieval_events"]), 0)
        self.assertIn("participant_code", payload["participants"][0])


if __name__ == "__main__":
    unittest.main()

