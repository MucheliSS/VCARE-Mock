from __future__ import annotations

from pathlib import Path

from ..models import AvbcPrinciple, CaseNode
from ..repositories.base import StudyRepository
from ..seed import load_avbc_principles


class ReferenceService:
    def __init__(self, repository: StudyRepository, app_root: Path) -> None:
        self.repository = repository
        self.app_root = app_root
        self._principles = load_avbc_principles(app_root)

    @property
    def principles(self) -> list[AvbcPrinciple]:
        return list(self._principles)

    def principles_for_node(self, node: CaseNode, limit: int = 3) -> list[AvbcPrinciple]:
        scored: list[tuple[int, AvbcPrinciple]] = []
        node_terms = set(node.node_tags + node.allowed_source_tags + node.reference_ids)
        for principle in self._principles:
            overlap = len(node_terms.intersection(principle.tags + [principle.id]))
            scored.append((overlap, principle))
        scored.sort(key=lambda item: (-item[0], item[1].title))
        selected = [item[1] for item in scored if item[0] > 0]
        if selected:
            return selected[:limit]
        return self._principles[:limit]

    def documents_for_node(self, node: CaseNode, limit: int = 3):
        docs = self.repository.list_source_documents()
        scored: list[tuple[int, object]] = []
        node_terms = set(node.node_tags + node.allowed_source_tags)
        for document in docs:
            overlap = len(node_terms.intersection(set(document.node_tags + document.source_tags)))
            scored.append((overlap, document))
        scored.sort(key=lambda item: (-item[0], item[1].title))
        return [item[1] for item in scored if item[0] > 0][:limit]

