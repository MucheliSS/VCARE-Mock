from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from ..adapters.embeddings import EmbeddingAdapter, cosine_similarity, tokenize
from ..models import CaseNode, RetrievedChunk, RetrievalEvent
from ..repositories.base import StudyRepository


def iso_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class RetrievalService:
    def __init__(self, repository: StudyRepository, embedding_adapter: EmbeddingAdapter, default_limit: int = 3) -> None:
        self.repository = repository
        self.embedding_adapter = embedding_adapter
        self.default_limit = default_limit

    def _score_chunk(self, query_embedding: list[float], query_tokens: list[str], chunk, node: CaseNode) -> float:
        semantic = cosine_similarity(query_embedding, chunk.embedding)
        token_hits = len([token for token in query_tokens if token in chunk.keywords]) * 0.08
        source_boost = len([tag for tag in chunk.source_tags if tag in node.allowed_source_tags]) * 0.16
        node_boost = len([tag for tag in chunk.node_tags if tag in node.node_tags]) * 0.20
        return semantic + token_hits + source_boost + node_boost

    def retrieve(
        self,
        session_id: str,
        node: CaseNode,
        learner_text: str,
        limit: int | None = None,
    ) -> tuple[list[RetrievedChunk], RetrievalEvent]:
        limit = limit or self.default_limit
        query_text = f"{node.title} {node.context} {node.decision_prompt} {learner_text}"
        query_tokens = tokenize(query_text)
        query_embedding = self.embedding_adapter.embed(query_text)
        ranked: list[tuple[float, object]] = []
        for chunk in self.repository.list_source_chunks():
            if node.allowed_source_tags and not any(tag in node.allowed_source_tags for tag in chunk.source_tags):
                continue
            if node.node_tags and not any(tag in node.node_tags for tag in chunk.node_tags):
                continue
            score = self._score_chunk(query_embedding, query_tokens, chunk, node)
            if score > 0.18:
                ranked.append((score, chunk))
        ranked.sort(key=lambda item: item[0], reverse=True)
        documents = {item.id: item for item in self.repository.list_source_documents()}
        retrieved: list[RetrievedChunk] = []
        scores: dict[str, float] = {}
        for score, chunk in ranked[:limit]:
            document = documents.get(chunk.document_id)
            rounded = round(score, 3)
            scores[chunk.id] = rounded
            retrieved.append(
                RetrievedChunk(
                    chunk_id=chunk.id,
                    document_id=chunk.document_id,
                    title=document.title if document else chunk.heading,
                    citation=document.citation if document else chunk.heading,
                    excerpt=chunk.content,
                    source_tags=list(chunk.source_tags),
                    node_tags=list(chunk.node_tags),
                    score=rounded,
                )
            )
        event = RetrievalEvent(
            id=str(uuid4()),
            session_id=session_id,
            node_id=node.id,
            query_text=query_text,
            top_k=limit,
            retrieved_chunk_ids=[item.chunk_id for item in retrieved],
            filters={"node_tags": list(node.node_tags), "source_tags": list(node.allowed_source_tags)},
            scores=scores,
            hit_count=len(retrieved),
            created_at=iso_now(),
        )
        return retrieved, event

