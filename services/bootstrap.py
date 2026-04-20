from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from ..adapters import APIChatLLMProvider, HashEmbeddingAdapter, HybridLLMProvider, MockLLMProvider
from ..config import AppConfig, load_config
from ..repositories import InMemoryRepository, PostgresRepository, StudyRepository
from ..seed import build_seed_state
from .auth import AuthService
from .case_generation import CaseGenerationService
from .export import ExportService
from .references import ReferenceService
from .retrieval import RetrievalService
from .sessions import SessionService


@dataclass(slots=True)
class ServiceContainer:
    config: AppConfig
    repository: StudyRepository
    auth: AuthService
    retrieval: RetrievalService
    sessions: SessionService
    exports: ExportService
    references: ReferenceService
    case_generation: CaseGenerationService
    using_memory_fallback: bool


def build_service_container(
    secret_values: Mapping[str, Any] | None = None,
    app_root: Path | None = None,
) -> ServiceContainer:
    config = load_config(secret_values)
    root = app_root or Path(__file__).resolve().parents[2]
    embedding_adapter = HashEmbeddingAdapter()
    seed_state = build_seed_state(
        repository_mode=config.repository_mode,
        prompt_version=config.prompt_version,
        evaluator_model_id=config.evaluator_model_id,
        writer_model_id=config.writer_model_id,
        app_version=config.app_version,
        app_root=root,
        embedding_adapter=embedding_adapter,
    )

    using_memory_fallback = False
    if config.use_postgres:
        repository: StudyRepository = PostgresRepository(config.database_url or "", seed_state)
    else:
        repository = InMemoryRepository(seed_state)
        using_memory_fallback = True

    fallback_provider = MockLLMProvider(config.evaluator_model_id, config.writer_model_id)
    primary_provider = None
    if config.use_live_llm:
        primary_provider = APIChatLLMProvider(
            api_key=config.llm_api_key or "",
            base_url=config.llm_base_url or "",
            evaluator_model_id=config.evaluator_model_id,
            writer_model_id=config.writer_model_id,
            app_title=config.llm_app_title,
            site_url=config.llm_site_url,
        )
    llm_provider = HybridLLMProvider(primary=primary_provider, fallback=fallback_provider)
    retrieval = RetrievalService(repository, embedding_adapter, config.top_k_retrieval)
    auth = AuthService(repository)
    sessions = SessionService(repository, llm_provider, retrieval, config.prompt_version)
    exports = ExportService(repository)
    references = ReferenceService(repository=repository, app_root=root)
    case_generation = CaseGenerationService(
        repository=repository,
        config=config,
        references=references,
        app_root=root,
    )
    return ServiceContainer(
        config=config,
        repository=repository,
        auth=auth,
        retrieval=retrieval,
        sessions=sessions,
        exports=exports,
        references=references,
        case_generation=case_generation,
        using_memory_fallback=using_memory_fallback,
    )
