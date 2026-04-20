from __future__ import annotations

import unittest
import uuid
import shutil
from pathlib import Path

from vcare_app.adapters import HashEmbeddingAdapter
from vcare_app.config import load_config
from vcare_app.repositories import InMemoryRepository
from vcare_app.seed import build_seed_state
from vcare_app.services.case_generation import CaseGenerationService
from vcare_app.services.references import ReferenceService

ROOT = Path(__file__).resolve().parents[1]


class CaseGenerationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.state = build_seed_state(
            repository_mode="memory",
            prompt_version="test-prompt",
            evaluator_model_id="mock-evaluator",
            writer_model_id="mock-writer",
            app_version="test",
            app_root=ROOT,
            embedding_adapter=HashEmbeddingAdapter(),
        )
        self.repository = InMemoryRepository(self.state)
        self.references = ReferenceService(self.repository, ROOT)

    def test_reference_service_returns_node_relevant_principles(self) -> None:
        case = self.repository.list_cases()[0]
        node = case.nodes[0]
        principles = self.references.principles_for_node(node)
        principle_ids = [item.id for item in principles]
        self.assertIn("avbc-evidence", principle_ids)
        self.assertIn("avbc-appropriateness", principle_ids)

    def test_case_generation_falls_back_without_live_api(self) -> None:
        service = CaseGenerationService(
            repository=self.repository,
            config=load_config({}),
            references=self.references,
            app_root=ROOT,
        )
        result = service.generate_case_draft(
            title="Antibiotic inertia variant",
            clinical_scenario="A patient is clinically improving but the team hesitates to narrow therapy.",
            learning_tensions="Balance stewardship against fear of under-treatment.",
        )
        self.assertEqual(result.generation_mode, "fallback")
        self.assertEqual(len(result.simulation_case.nodes), 4)
        self.assertTrue(result.simulation_case.authoring_notes)

    def test_case_generation_save_persists_case_file_and_repository_state(self) -> None:
        tmp_root = ROOT / ".tmp-test-case-generation" / str(uuid.uuid4())
        (tmp_root / "cases").mkdir(parents=True, exist_ok=True)
        try:
            service = CaseGenerationService(
                repository=self.repository,
                config=load_config({}),
                references=self.references,
                app_root=tmp_root,
            )
            result = service.generate_case_draft(
                title="Early discharge with family pressure",
                clinical_scenario="A patient wants to leave, while the team is unsure whether caution is clinical or organisational.",
                learning_tensions="Keep safety-netting concrete while avoiding an unnecessary bed-day.",
            )
            saved_path = service.save_case_draft(result)
            self.assertTrue(saved_path.exists())
            self.assertIsNotNone(self.repository.get_case(result.simulation_case.id))
        finally:
            if tmp_root.exists():
                shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
