from __future__ import annotations

import json
from dataclasses import asdict

from ..models import (
    DatabaseState,
    EvaluationEvent,
    FollowUpSurvey,
    RetrievalEvent,
    SessionReflection,
    SessionTurn,
    StudyParticipant,
    StudySession,
    User,
    state_from_dict,
)
from .base import StudyRepository

SNAPSHOT_ID = "vcare-streamlit-prototype-v1"


class PostgresRepository(StudyRepository):
    def __init__(self, database_url: str, seed_state: DatabaseState) -> None:
        try:
            import psycopg
        except ImportError as exc:
            raise RuntimeError("psycopg is required for Postgres repository mode.") from exc
        self.psycopg = psycopg
        self.database_url = database_url
        self._ensure_snapshot(seed_state)

    def _connect(self):
        return self.psycopg.connect(self.database_url)

    def _ensure_snapshot(self, seed_state: DatabaseState) -> None:
        with self._connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS app_snapshot (
                  snapshot_id TEXT PRIMARY KEY,
                  state_json JSONB NOT NULL,
                  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
            cursor.execute("SELECT state_json FROM app_snapshot WHERE snapshot_id = %s", (SNAPSHOT_ID,))
            row = cursor.fetchone()
            if row is None:
                cursor.execute(
                    """
                    INSERT INTO app_snapshot (snapshot_id, state_json)
                    VALUES (%s, %s::jsonb)
                    """,
                    (SNAPSHOT_ID, json.dumps(asdict(seed_state))),
                )
            connection.commit()

    def get_state(self) -> DatabaseState:
        with self._connect() as connection, connection.cursor() as cursor:
            cursor.execute("SELECT state_json FROM app_snapshot WHERE snapshot_id = %s", (SNAPSHOT_ID,))
            row = cursor.fetchone()
        if row is None:
            raise RuntimeError("Prototype snapshot not found in Postgres.")
        payload = row[0]
        if isinstance(payload, str):
            payload = json.loads(payload)
        return state_from_dict(payload)

    def save_state(self, state: DatabaseState) -> None:
        payload = json.dumps(asdict(state))
        with self._connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE app_snapshot
                SET state_json = %s::jsonb, updated_at = NOW()
                WHERE snapshot_id = %s
                """,
                (payload, SNAPSHOT_ID),
            )
            connection.commit()

    def _mutate_list(self, items: list, item, key: str = "id") -> None:
        for index, existing in enumerate(items):
            if getattr(existing, key) == getattr(item, key):
                items[index] = item
                return
        items.append(item)

    def get_user_by_email(self, email: str) -> User | None:
        return next((user for user in self.get_state().users if user.email.lower() == email.lower()), None)

    def get_user_by_id(self, user_id: str) -> User | None:
        return next((user for user in self.get_state().users if user.id == user_id), None)

    def list_users(self, role: str | None = None) -> list[User]:
        users = self.get_state().users
        return [user for user in users if role is None or user.role == role]

    def list_cases(self):
        return self.get_state().cases

    def get_case(self, case_id: str):
        return next((item for item in self.get_state().cases if item.id == case_id), None)

    def upsert_case(self, simulation_case) -> None:
        state = self.get_state()
        self._mutate_list(state.cases, simulation_case)
        self.save_state(state)

    def list_source_documents(self):
        return self.get_state().source_documents

    def list_source_chunks(self):
        return self.get_state().source_chunks

    def list_participants(self):
        return self.get_state().participants

    def get_participant_by_user(self, user_id: str):
        return next((item for item in self.get_state().participants if item.user_id == user_id), None)

    def update_participant(self, participant: StudyParticipant) -> None:
        state = self.get_state()
        self._mutate_list(state.participants, participant)
        self.save_state(state)

    def list_sessions(self, participant_id: str | None = None):
        sessions = self.get_state().sessions
        return [session for session in sessions if participant_id is None or session.participant_id == participant_id]

    def get_session(self, session_id: str):
        return next((item for item in self.get_state().sessions if item.id == session_id), None)

    def upsert_session(self, session: StudySession) -> None:
        state = self.get_state()
        self._mutate_list(state.sessions, session)
        self.save_state(state)

    def list_turns(self, session_id: str):
        turns = [turn for turn in self.get_state().turns if turn.session_id == session_id]
        return sorted(turns, key=lambda item: item.turn_index)

    def add_turn(self, turn: SessionTurn) -> None:
        state = self.get_state()
        self._mutate_list(state.turns, turn)
        self.save_state(state)

    def list_evaluation_events(self, session_id: str | None = None):
        items = self.get_state().evaluation_events
        return [item for item in items if session_id is None or item.session_id == session_id]

    def add_evaluation_event(self, event: EvaluationEvent) -> None:
        state = self.get_state()
        self._mutate_list(state.evaluation_events, event)
        self.save_state(state)

    def list_retrieval_events(self, session_id: str | None = None):
        items = self.get_state().retrieval_events
        return [item for item in items if session_id is None or item.session_id == session_id]

    def add_retrieval_event(self, event: RetrievalEvent) -> None:
        state = self.get_state()
        self._mutate_list(state.retrieval_events, event)
        self.save_state(state)

    def list_reflections(self, session_id: str | None = None):
        items = self.get_state().reflections
        return [item for item in items if session_id is None or item.session_id == session_id]

    def upsert_reflection(self, reflection: SessionReflection) -> None:
        state = self.get_state()
        self._mutate_list(state.reflections, reflection)
        self.save_state(state)

    def list_follow_ups(self, participant_id: str | None = None):
        items = self.get_state().follow_ups
        return [item for item in items if participant_id is None or item.participant_id == participant_id]

    def upsert_follow_up(self, survey: FollowUpSurvey) -> None:
        state = self.get_state()
        self._mutate_list(state.follow_ups, survey)
        self.save_state(state)
