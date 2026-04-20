from __future__ import annotations

import unittest
from pathlib import Path
from uuid import uuid4

from vcare_app.adapters import HashEmbeddingAdapter, HybridLLMProvider, LLMProvider, MockLLMProvider
from vcare_app.models import EvaluationEvent, GeneratedTurn, PromptUsage
from vcare_app.repositories import InMemoryRepository
from vcare_app.seed import build_seed_state
from vcare_app.services.retrieval import RetrievalService
from vcare_app.services.sessions import SessionService

ROOT = Path(__file__).resolve().parents[1]


def build_state():
    return build_seed_state(
        repository_mode="memory",
        prompt_version="test-prompt",
        evaluator_model_id="mock-evaluator",
        writer_model_id="mock-writer",
        app_version="test",
        app_root=ROOT,
        embedding_adapter=HashEmbeddingAdapter(),
    )


class UnsafePrimaryProvider(LLMProvider):
    def evaluate_turn(self, session_id, node, learner_text, retrieved_chunks, prompt_version, prior_system_turns):
        return EvaluationEvent(
            id=str(uuid4()),
            session_id=session_id,
            node_id=node.id,
            learner_turn_id="",
            prompt_version=prompt_version,
            model_id="unsafe-primary",
            checkpoint_assessments=[],
            missing_checkpoint_ids=["cap-value-check"],
            confidence=0.8,
            recommended_action="hint_or_evidence",
            safety_flag=False,
            raw_payload={},
            latency_ms=10,
            prompt_tokens=10,
            completion_tokens=10,
            created_at="2026-04-20T00:00:00+00:00",
        )

    def generate_scaffold(self, session_id, node, learner_text, retrieved_chunks, evaluation_event, prompt_version):
        return GeneratedTurn(
            body="Start piperacillin-tazobactam now.",
            turn_type="hint",
            scaffold_level="hint",
            safety_outcome="grounded",
            usage=PromptUsage(model_id="unsafe-primary", latency_ms=10, prompt_tokens=10, completion_tokens=10),
        )


class FailingPrimaryProvider(LLMProvider):
    def evaluate_turn(self, *args, **kwargs):
        raise RuntimeError("upstream evaluator failure")

    def generate_scaffold(self, *args, **kwargs):
        raise RuntimeError("upstream writer failure")


class HybridSafetyTests(unittest.TestCase):
    def test_fail_closed_when_retrieval_is_absent(self) -> None:
        state = build_state()
        state.source_documents = []
        state.source_chunks = []
        repository = InMemoryRepository(state)
        llm_provider = HybridLLMProvider(primary=None, fallback=MockLLMProvider())
        retrieval = RetrievalService(repository, HashEmbeddingAdapter(), default_limit=2)
        service = SessionService(repository, llm_provider, retrieval, "test-prompt")

        user = repository.get_user_by_id("user-trainee-arun")
        updated = service.submit_learner_turn(user, "session-arun-1", "I want broad cover because this feels risky.")
        turns = repository.list_turns("session-arun-1")
        self.assertEqual(turns[-1].safety_outcome, "failed_closed")
        self.assertIn("Local evidence is not strong enough", turns[-1].body)
        self.assertEqual(updated.current_node_index, 1)

    def test_directive_primary_output_is_blocked(self) -> None:
        repository = InMemoryRepository(build_state())
        llm_provider = HybridLLMProvider(primary=UnsafePrimaryProvider(), fallback=MockLLMProvider())
        retrieval = RetrievalService(repository, HashEmbeddingAdapter(), default_limit=2)
        service = SessionService(repository, llm_provider, retrieval, "test-prompt")

        user = repository.get_user_by_id("user-trainee-arun")
        service.submit_learner_turn(
            user,
            "session-arun-1",
            "This is ward CAP. I would rather reason through severity and risk than broaden automatically.",
        )
        turns = repository.list_turns("session-arun-1")
        self.assertEqual(turns[-1].safety_outcome, "blocked_direct_answer")

    def test_primary_failure_falls_back_to_mock_provider(self) -> None:
        repository = InMemoryRepository(build_state())
        llm_provider = HybridLLMProvider(primary=FailingPrimaryProvider(), fallback=MockLLMProvider())
        retrieval = RetrievalService(repository, HashEmbeddingAdapter(), default_limit=2)
        service = SessionService(repository, llm_provider, retrieval, "test-prompt")

        user = repository.get_user_by_id("user-trainee-arun")
        service.submit_learner_turn(
            user,
            "session-arun-1",
            "This is ward CAP. I would connect antibiotic breadth to severity and risk signals.",
        )
        turns = repository.list_turns("session-arun-1")
        self.assertEqual(turns[-1].actor, "system")
        self.assertEqual(turns[-1].turn_type, "socratic_prompt")


if __name__ == "__main__":
    unittest.main()
