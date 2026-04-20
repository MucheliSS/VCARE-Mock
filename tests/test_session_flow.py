from __future__ import annotations

import unittest
from pathlib import Path

from vcare_app.adapters import HashEmbeddingAdapter, HybridLLMProvider, MockLLMProvider
from vcare_app.repositories import InMemoryRepository
from vcare_app.seed import build_seed_state
from vcare_app.services.retrieval import RetrievalService
from vcare_app.services.sessions import SessionService

ROOT = Path(__file__).resolve().parents[1]


def build_service(primary=None):
    state = build_seed_state(
        repository_mode="memory",
        prompt_version="test-prompt",
        evaluator_model_id="mock-evaluator",
        writer_model_id="mock-writer",
        app_version="test",
        app_root=ROOT,
        embedding_adapter=HashEmbeddingAdapter(),
    )
    repository = InMemoryRepository(state)
    llm_provider = HybridLLMProvider(primary=primary, fallback=MockLLMProvider())
    retrieval = RetrievalService(repository, HashEmbeddingAdapter(), default_limit=2)
    service = SessionService(repository, llm_provider, retrieval, "test-prompt")
    return repository, service


class SessionFlowTests(unittest.TestCase):
    def test_scaffolded_session_requires_learner_turn_before_system_prompt(self) -> None:
        repository, service = build_service()
        user = repository.get_user_by_id("user-trainee-arun")
        session = repository.get_session("session-arun-1")
        self.assertEqual(session.condition, "scaffolded")
        self.assertEqual(len(repository.list_turns(session.id)), 0)

        updated = service.submit_learner_turn(
            user,
            session.id,
            "This is ward CAP. I would link breadth to severity and resistant-organism risk before escalating.",
        )
        turns = repository.list_turns(session.id)
        self.assertEqual(updated.current_turn_index, 2)
        self.assertEqual(turns[0].actor, "learner")
        self.assertEqual(turns[1].actor, "system")
        self.assertEqual(turns[1].turn_type, "socratic_prompt")

    def test_control_session_advances_without_system_turn(self) -> None:
        repository, service = build_service()
        user = repository.get_user_by_id("user-trainee-bea")
        session = repository.get_session("session-bea-1")
        self.assertEqual(session.condition, "control")

        updated = service.submit_learner_turn(
            user,
            session.id,
            "I would keep therapy proportionate to severity and avoid broadening without a plausible resistant-organism risk.",
        )
        turns = repository.list_turns(session.id)
        self.assertEqual(updated.current_node_index, 1)
        self.assertEqual(len(turns), 1)
        self.assertEqual(turns[0].actor, "learner")

    def test_second_session_stays_locked_until_first_is_complete(self) -> None:
        repository, service = build_service()
        participant = service.get_participant_for_user("user-trainee-arun")
        second_session = repository.get_session("session-arun-2")
        self.assertFalse(service.is_session_unlocked(participant, second_session))

    def test_follow_up_is_scheduled_after_both_sessions_complete(self) -> None:
        repository, service = build_service()
        user = repository.get_user_by_id("user-trainee-arun")
        first_session = repository.get_session("session-arun-1")
        second_session = repository.get_session("session-arun-2")
        first_session.status = "complete"
        second_session.status = "awaiting_reflection"
        repository.upsert_session(first_session)
        repository.upsert_session(second_session)

        service.submit_reflection(user, second_session.id, "The scaffold changed how I justified narrowing.", 82)
        participant = repository.get_participant_by_user(user.id)
        self.assertIsNotNone(participant.follow_up_due_at)


if __name__ == "__main__":
    unittest.main()

