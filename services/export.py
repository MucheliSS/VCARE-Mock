from __future__ import annotations

from ..models import dataclass_to_dict
from ..repositories.base import StudyRepository


class ExportService:
    def __init__(self, repository: StudyRepository) -> None:
        self.repository = repository

    def export_bundle(self) -> dict[str, object]:
        state = self.repository.get_state()
        participant_codes = {
            participant.id: f"P{index + 1:02d}"
            for index, participant in enumerate(state.participants)
        }
        return {
            "metadata": dataclass_to_dict(state.metadata),
            "participants": [
                {
                    "participant_code": participant_codes.get(participant.id),
                    "consent_status": participant.consent_status,
                    "counterbalance_group": participant.counterbalance_group,
                    "released": participant.released,
                    "follow_up_due_at": participant.follow_up_due_at,
                }
                for participant in state.participants
            ],
            "sessions": [
                {
                    "session_id": session.id,
                    "participant_code": participant_codes.get(session.participant_id),
                    "case_id": session.case_id,
                    "sequence": session.sequence,
                    "condition": session.condition,
                    "status": session.status,
                    "blinded_label": session.blinded_label,
                    "prompt_version": session.prompt_version,
                    "evaluator_model_id": session.evaluator_model_id,
                    "writer_model_id": session.writer_model_id,
                }
                for session in state.sessions
            ],
            "turns": [dataclass_to_dict(turn) for turn in state.turns],
            "evaluation_events": [dataclass_to_dict(item) for item in state.evaluation_events],
            "retrieval_events": [dataclass_to_dict(item) for item in state.retrieval_events],
            "reflections": [dataclass_to_dict(item) for item in state.reflections],
            "follow_ups": [dataclass_to_dict(item) for item in state.follow_ups],
            "source_documents": [dataclass_to_dict(item) for item in state.source_documents],
            "source_chunks": [dataclass_to_dict(item) for item in state.source_chunks],
        }

