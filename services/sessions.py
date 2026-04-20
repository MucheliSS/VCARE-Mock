from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from ..models import FollowUpSurvey, SessionReflection, SessionTurn, StudyParticipant, StudySession, User
from ..repositories.base import StudyRepository
from .retrieval import RetrievalService


def iso_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class SessionService:
    def __init__(
        self,
        repository: StudyRepository,
        llm_provider,
        retrieval_service: RetrievalService,
        prompt_version: str,
    ) -> None:
        self.repository = repository
        self.llm_provider = llm_provider
        self.retrieval_service = retrieval_service
        self.prompt_version = prompt_version

    def get_participant_for_user(self, user_id: str) -> StudyParticipant | None:
        return self.repository.get_participant_by_user(user_id)

    def get_session_case(self, session: StudySession):
        return self.repository.get_case(session.case_id)

    def get_session_turns(self, session_id: str):
        return self.repository.list_turns(session_id)

    def list_participant_sessions(self, participant_id: str):
        return sorted(self.repository.list_sessions(participant_id), key=lambda item: item.sequence)

    def is_session_unlocked(self, participant: StudyParticipant, session: StudySession) -> bool:
        if not participant.released or participant.consent_status != "consented":
            return False
        prior_sessions = [item for item in self.list_participant_sessions(participant.id) if item.sequence < session.sequence]
        return all(item.status == "complete" for item in prior_sessions)

    def build_node_transcript(self, session: StudySession):
        simulation_case = self.get_session_case(session)
        turns = self.get_session_turns(session.id)
        return [(node, [turn for turn in turns if turn.node_id == node.id]) for node in simulation_case.nodes]

    def _assert_session_access(self, user: User, session: StudySession) -> StudyParticipant:
        participant = self.get_participant_for_user(user.id)
        if participant is None or session.participant_id != participant.id:
            raise ValueError("This session does not belong to the current trainee.")
        return participant

    def _advance_if_complete(self, session: StudySession, total_nodes: int) -> None:
        if session.current_node_index >= total_nodes:
            session.status = "awaiting_reflection"

    def submit_learner_turn(self, user: User, session_id: str, learner_text: str) -> StudySession:
        session = self.repository.get_session(session_id)
        if session is None:
            raise ValueError("Session not found.")
        participant = self._assert_session_access(user, session)
        if not self.is_session_unlocked(participant, session):
            raise ValueError("This session is locked.")
        if session.status in {"awaiting_reflection", "complete"}:
            raise ValueError("This session is no longer accepting responses.")

        simulation_case = self.get_session_case(session)
        current_node = simulation_case.nodes[session.current_node_index]
        prior_turns = [turn for turn in self.repository.list_turns(session.id) if turn.node_id == current_node.id]
        prior_system_turns = len([turn for turn in prior_turns if turn.actor == "system"])

        learner_turn = SessionTurn(
            id=str(uuid4()),
            session_id=session.id,
            node_id=current_node.id,
            turn_index=session.current_turn_index,
            turn_type="learner_input",
            scaffold_level="none",
            actor="learner",
            body=learner_text.strip(),
            retrieved_chunk_ids=[],
            evaluation_event_id=None,
            safety_outcome="not_applicable",
            prompt_version=self.prompt_version,
            model_id=None,
            latency_ms=None,
            prompt_tokens=None,
            completion_tokens=None,
            created_at=iso_now(),
        )
        self.repository.add_turn(learner_turn)
        session.current_turn_index += 1
        session.status = "active"
        session.updated_at = iso_now()

        retrieved_chunks, retrieval_event = self.retrieval_service.retrieve(session.id, current_node, learner_text)
        self.repository.add_retrieval_event(retrieval_event)

        evaluation = self.llm_provider.evaluate_turn(
            session_id=session.id,
            node=current_node,
            learner_text=learner_text,
            retrieved_chunks=retrieved_chunks,
            prompt_version=self.prompt_version,
            prior_system_turns=prior_system_turns,
        )
        evaluation.learner_turn_id = learner_turn.id
        self.repository.add_evaluation_event(evaluation)

        if session.condition == "control" or evaluation.recommended_action == "close_node":
            session.current_node_index += 1
            self._advance_if_complete(session, len(simulation_case.nodes))
            self.repository.upsert_session(session)
            return session

        generated = self.llm_provider.generate_scaffold(
            session_id=session.id,
            node=current_node,
            learner_text=learner_text,
            retrieved_chunks=retrieved_chunks,
            evaluation_event=evaluation,
            prompt_version=self.prompt_version,
        )
        system_turn = SessionTurn(
            id=str(uuid4()),
            session_id=session.id,
            node_id=current_node.id,
            turn_index=session.current_turn_index,
            turn_type=generated.turn_type,
            scaffold_level=generated.scaffold_level,
            actor="system",
            body=generated.body,
            retrieved_chunk_ids=[item.chunk_id for item in retrieved_chunks],
            evaluation_event_id=evaluation.id,
            safety_outcome=generated.safety_outcome,
            prompt_version=self.prompt_version,
            model_id=generated.usage.model_id,
            latency_ms=generated.usage.latency_ms,
            prompt_tokens=generated.usage.prompt_tokens,
            completion_tokens=generated.usage.completion_tokens,
            created_at=iso_now(),
        )
        self.repository.add_turn(system_turn)
        session.current_turn_index += 1
        if generated.safety_outcome in {"failed_closed", "blocked_direct_answer"}:
            session.current_node_index += 1
            self._advance_if_complete(session, len(simulation_case.nodes))
        session.updated_at = iso_now()
        self.repository.upsert_session(session)
        return session

    def submit_reflection(self, user: User, session_id: str, reflection_text: str, sus_score: int) -> None:
        session = self.repository.get_session(session_id)
        if session is None:
            raise ValueError("Session not found.")
        participant = self._assert_session_access(user, session)
        reflection = SessionReflection(
            id=f"reflection-{session.id}",
            session_id=session.id,
            reflection_text=reflection_text.strip(),
            sus_score=sus_score,
            created_at=iso_now(),
        )
        self.repository.upsert_reflection(reflection)
        session.status = "complete"
        session.updated_at = iso_now()
        self.repository.upsert_session(session)
        self._schedule_follow_up_if_eligible(participant)

    def _schedule_follow_up_if_eligible(self, participant: StudyParticipant) -> None:
        sessions = self.list_participant_sessions(participant.id)
        if sessions and all(session.status == "complete" for session in sessions):
            if participant.follow_up_due_at is None:
                participant.follow_up_due_at = (datetime.now(timezone.utc).replace(microsecond=0) + timedelta(days=30)).isoformat()
                self.repository.update_participant(participant)

    def submit_follow_up(self, user: User, awareness_shift: bool, applied_without_ai: bool, example: str) -> None:
        participant = self.get_participant_for_user(user.id)
        if participant is None:
            raise ValueError("Participant not found.")
        survey = FollowUpSurvey(
            id=f"followup-{participant.id}",
            participant_id=participant.id,
            awareness_shift=awareness_shift,
            applied_without_ai=applied_without_ai,
            example=example.strip(),
            status="completed",
            created_at=iso_now(),
        )
        self.repository.upsert_follow_up(survey)

    def update_participant_settings(
        self,
        participant_id: str,
        consent_status: str,
        counterbalance_group: str,
        released: bool,
    ) -> None:
        participant = next((item for item in self.repository.list_participants() if item.id == participant_id), None)
        if participant is None:
            raise ValueError("Participant not found.")
        participant.consent_status = consent_status
        participant.counterbalance_group = counterbalance_group
        participant.released = released
        self.repository.update_participant(participant)
        ordered_conditions = ["scaffolded", "control"] if counterbalance_group == "AB" else ["control", "scaffolded"]
        sessions = self.list_participant_sessions(participant.id)
        for index, session in enumerate(sessions):
            if index < len(ordered_conditions):
                session.condition = ordered_conditions[index]
                self.repository.upsert_session(session)
