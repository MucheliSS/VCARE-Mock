from __future__ import annotations

from abc import ABC, abstractmethod

from ..models import (
    DatabaseState,
    EvaluationEvent,
    FollowUpSurvey,
    RetrievalEvent,
    SessionReflection,
    SessionTurn,
    SimulationCase,
    SourceChunk,
    SourceDocument,
    StudyParticipant,
    StudySession,
    User,
)


class StudyRepository(ABC):
    @abstractmethod
    def get_state(self) -> DatabaseState:
        raise NotImplementedError

    @abstractmethod
    def save_state(self, state: DatabaseState) -> None:
        raise NotImplementedError

    @abstractmethod
    def get_user_by_email(self, email: str) -> User | None:
        raise NotImplementedError

    @abstractmethod
    def get_user_by_id(self, user_id: str) -> User | None:
        raise NotImplementedError

    @abstractmethod
    def list_users(self, role: str | None = None) -> list[User]:
        raise NotImplementedError

    @abstractmethod
    def list_cases(self) -> list[SimulationCase]:
        raise NotImplementedError

    @abstractmethod
    def get_case(self, case_id: str) -> SimulationCase | None:
        raise NotImplementedError

    @abstractmethod
    def upsert_case(self, simulation_case: SimulationCase) -> None:
        raise NotImplementedError

    @abstractmethod
    def list_source_documents(self) -> list[SourceDocument]:
        raise NotImplementedError

    @abstractmethod
    def list_source_chunks(self) -> list[SourceChunk]:
        raise NotImplementedError

    @abstractmethod
    def list_participants(self) -> list[StudyParticipant]:
        raise NotImplementedError

    @abstractmethod
    def get_participant_by_user(self, user_id: str) -> StudyParticipant | None:
        raise NotImplementedError

    @abstractmethod
    def update_participant(self, participant: StudyParticipant) -> None:
        raise NotImplementedError

    @abstractmethod
    def list_sessions(self, participant_id: str | None = None) -> list[StudySession]:
        raise NotImplementedError

    @abstractmethod
    def get_session(self, session_id: str) -> StudySession | None:
        raise NotImplementedError

    @abstractmethod
    def upsert_session(self, session: StudySession) -> None:
        raise NotImplementedError

    @abstractmethod
    def list_turns(self, session_id: str) -> list[SessionTurn]:
        raise NotImplementedError

    @abstractmethod
    def add_turn(self, turn: SessionTurn) -> None:
        raise NotImplementedError

    @abstractmethod
    def list_evaluation_events(self, session_id: str | None = None) -> list[EvaluationEvent]:
        raise NotImplementedError

    @abstractmethod
    def add_evaluation_event(self, event: EvaluationEvent) -> None:
        raise NotImplementedError

    @abstractmethod
    def list_retrieval_events(self, session_id: str | None = None) -> list[RetrievalEvent]:
        raise NotImplementedError

    @abstractmethod
    def add_retrieval_event(self, event: RetrievalEvent) -> None:
        raise NotImplementedError

    @abstractmethod
    def list_reflections(self, session_id: str | None = None) -> list[SessionReflection]:
        raise NotImplementedError

    @abstractmethod
    def upsert_reflection(self, reflection: SessionReflection) -> None:
        raise NotImplementedError

    @abstractmethod
    def list_follow_ups(self, participant_id: str | None = None) -> list[FollowUpSurvey]:
        raise NotImplementedError

    @abstractmethod
    def upsert_follow_up(self, survey: FollowUpSurvey) -> None:
        raise NotImplementedError
