from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..config import AppConfig
from ..models import CaseNode, HintStep, ReasoningCheckpoint, SimulationCase, dataclass_to_dict
from ..repositories.base import StudyRepository
from .references import ReferenceService


@dataclass(slots=True)
class CaseGenerationResult:
    simulation_case: SimulationCase
    raw_payload: dict[str, Any]
    generation_mode: str
    model_id: str
    warnings: list[str]


def _slugify(value: str) -> str:
    lowered = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return lowered or "generated-case"


def _strip_code_fence(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = re.sub(r"^```(?:json)?", "", stripped).strip()
        stripped = re.sub(r"```$", "", stripped).strip()
    return stripped


def _extract_json(text: str) -> dict[str, Any]:
    stripped = _strip_code_fence(text)
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", stripped, flags=re.DOTALL)
        if not match:
            raise
        return json.loads(match.group(0))


def _default_nodes() -> list[dict[str, Any]]:
    return [
        {
            "id": "node-initial-antibiotic",
            "title": "Initial empiric plan",
            "node_tags": ["initial_therapy", "stewardship", "value"],
            "allowed_source_tags": ["cap", "severity", "stewardship", "value", "initial_therapy"],
            "reference_ids": ["avbc-evidence", "avbc-appropriateness"],
        },
        {
            "id": "node-48h-review",
            "title": "48-hour review and de-escalation",
            "node_tags": ["48h_review", "de_escalation", "stewardship"],
            "allowed_source_tags": ["review", "cultures", "de-escalation", "stewardship", "value"],
            "reference_ids": ["avbc-sustainability", "avbc-appropriateness"],
        },
        {
            "id": "node-iv-oral",
            "title": "IV-to-oral switch and duration",
            "node_tags": ["iv_to_oral", "duration", "value"],
            "allowed_source_tags": ["iv_to_oral", "duration", "discharge", "stewardship", "value"],
            "reference_ids": ["avbc-evidence", "avbc-right-care"],
        },
        {
            "id": "node-discharge",
            "title": "Discharge, burden, and safety-netting",
            "node_tags": ["discharge", "patient_burden", "follow_up", "value"],
            "allowed_source_tags": ["discharge", "follow_up", "patient_burden", "value", "stewardship"],
            "reference_ids": ["avbc-patient-centred", "avbc-right-care"],
        },
    ]


class CaseGenerationService:
    def __init__(
        self,
        repository: StudyRepository,
        config: AppConfig,
        references: ReferenceService,
        app_root: Path,
    ) -> None:
        self.repository = repository
        self.config = config
        self.references = references
        self.app_root = app_root

    def _post(self, model_id: str, messages: list[dict[str, str]], temperature: float = 0.4) -> dict[str, Any]:
        payload = {
            "model": model_id,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": 2400,
        }
        request = urllib.request.Request(
            url=f"{self.config.llm_base_url.rstrip('/')}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            method="POST",
            headers={
                "Authorization": f"Bearer {self.config.llm_api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": self.config.llm_site_url or "https://example.local/vcare-sg",
                "X-Title": self.config.llm_app_title,
            },
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.loads(response.read().decode("utf-8"))

    def _normalise_case_payload(
        self,
        payload: dict[str, Any],
        title: str,
        clinical_scenario: str,
        learning_tensions: str,
    ) -> SimulationCase:
        default_nodes = _default_nodes()
        raw_nodes = payload.get("nodes", [])
        nodes: list[CaseNode] = []
        for index, default in enumerate(default_nodes):
            source_node = raw_nodes[index] if index < len(raw_nodes) else {}
            checkpoints = source_node.get("checkpoints") or [
                {
                    "id": f"{default['id']}-checkpoint-1",
                    "label": f"Core reasoning checkpoint for {default['title']}",
                    "rubric_dimension_id": "clinical_proportionality",
                    "importance": "core",
                    "keywords": ["value", "risk", "evidence"],
                    "evidence_tags": default["allowed_source_tags"][:3],
                    "success_signal": "The learner names a defensible value-conscious rationale.",
                }
            ]
            hint_ladder = source_node.get("hint_ladder") or [
                {
                    "level": "hint",
                    "prompt_template": f"Hint: revisit the trade-offs at stake in {default['title'].lower()}.",
                },
                {
                    "level": "evidence_summary",
                    "prompt_template": "Evidence summary: return to the curated evidence and justify the narrowest safe plan.",
                },
            ]
            nodes.append(
                CaseNode(
                    id=default["id"],
                    title=source_node.get("title") or default["title"],
                    context=source_node.get("context") or clinical_scenario,
                    decision_prompt=source_node.get("decision_prompt") or f"How would you approach {default['title'].lower()} in this case?",
                    reflection_prompt=source_node.get("reflection_prompt") or f"What changed in your thinking during {default['title'].lower()}?",
                    node_tags=list(source_node.get("node_tags") or default["node_tags"]),
                    allowed_source_tags=list(source_node.get("allowed_source_tags") or default["allowed_source_tags"]),
                    reference_ids=list(source_node.get("reference_ids") or default["reference_ids"]),
                    socratic_prompts=list(source_node.get("socratic_prompts") or [
                        f"What assumption is making {default['title'].lower()} feel easier than it should?",
                        "If you had to defend the narrower or lower-burden option, what evidence would actually support it?",
                    ]),
                    checkpoints=[ReasoningCheckpoint(**item) for item in checkpoints],
                    hint_ladder=[HintStep(**item) for item in hint_ladder],
                )
            )

        case_title = payload.get("title") or title
        slug = _slugify(payload.get("slug") or case_title)
        authoring_notes = list(payload.get("authoring_notes") or [])
        if learning_tensions:
            authoring_notes.append(f"Learning tensions supplied by user: {learning_tensions}")
        return SimulationCase(
            id=f"case-{slug}",
            slug=slug,
            title=case_title,
            discipline=str(payload.get("discipline") or "Infectious Diseases"),
            corpus_version=str(payload.get("corpus_version") or "sg-cap-curated-v1"),
            case_version=str(payload.get("case_version") or "1.0.0-draft"),
            condition_pair="generated",
            briefing=str(payload.get("briefing") or clinical_scenario),
            internal_only=True,
            authoring_notes=authoring_notes,
            nodes=nodes,
        )

    def _deterministic_case(
        self,
        title: str,
        clinical_scenario: str,
        learning_tensions: str,
    ) -> CaseGenerationResult:
        template = self.repository.list_cases()[0]
        payload = dataclass_to_dict(template)
        payload["title"] = title
        payload["slug"] = _slugify(title)
        payload["briefing"] = clinical_scenario
        payload["authoring_notes"] = [
            "Deterministic fallback used because no live OpenRouter case generator was configured.",
            f"Learning tensions: {learning_tensions or 'Not supplied'}",
        ]
        case = self._normalise_case_payload(payload, title, clinical_scenario, learning_tensions)
        return CaseGenerationResult(
            simulation_case=case,
            raw_payload=payload,
            generation_mode="fallback",
            model_id="deterministic-template",
            warnings=["Live case generation was unavailable, so a deterministic draft was created."],
        )

    def generate_case_draft(
        self,
        title: str,
        clinical_scenario: str,
        learning_tensions: str,
    ) -> CaseGenerationResult:
        if not (self.config.llm_api_key and self.config.llm_base_url):
            return self._deterministic_case(title, clinical_scenario, learning_tensions)

        principle_block = "\n".join(
            f"- {item.id}: {item.title} | {item.principle} | why={item.why_it_matters} | source={item.source_title} ({item.source_url})"
            for item in self.references.principles
        )
        corpus_block = "\n".join(
            f"- {doc.id}: {doc.title} | tags={', '.join(doc.source_tags)} | summary={doc.summary} | source={doc.provenance_url}"
            for doc in self.repository.list_source_documents()
        )
        node_shapes = json.dumps(_default_nodes(), indent=2)
        messages = [
            {
                "role": "system",
                "content": (
                    "You are VCARE Case Studio. Generate a simulation case draft for a value-conscious clinical reasoning platform. "
                    "The draft must preserve the think-first design, avoid answer-first prompts, and explicitly align with AVBC principles. "
                    "Return JSON only."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Create one draft case.\n"
                    f"title={title}\n"
                    f"clinical_scenario={clinical_scenario}\n"
                    f"learning_tensions={learning_tensions}\n\n"
                    f"Use exactly four nodes following this structural template and ids:\n{node_shapes}\n\n"
                    f"Available AVBC principles:\n{principle_block}\n\n"
                    f"Available curated source documents:\n{corpus_block}\n\n"
                    "Return JSON with fields title, slug, discipline, corpus_version, case_version, briefing, authoring_notes, nodes. "
                    "Each node must include title, context, decision_prompt, reflection_prompt, node_tags, allowed_source_tags, reference_ids, "
                    "socratic_prompts, checkpoints, hint_ladder. "
                    "Every node needs 2 socratic prompts, at least 2 checkpoints, and 2 hint ladder entries. "
                    "reference_ids must refer to AVBC principle ids. "
                    "Keep the case grounded in Singapore-style value-conscious care."
                ),
            },
        ]
        try:
            response = self._post(self.config.case_generator_model_id, messages)
            content = response["choices"][0]["message"]["content"]
            parsed = _extract_json(content)
            case = self._normalise_case_payload(parsed, title, clinical_scenario, learning_tensions)
            return CaseGenerationResult(
                simulation_case=case,
                raw_payload=parsed,
                generation_mode="openrouter",
                model_id=self.config.case_generator_model_id,
                warnings=[],
            )
        except (KeyError, json.JSONDecodeError, urllib.error.URLError, TimeoutError):
            fallback = self._deterministic_case(title, clinical_scenario, learning_tensions)
            fallback.warnings.append("OpenRouter generation failed, so the app fell back to a deterministic draft.")
            return fallback

    def save_case_draft(self, result: CaseGenerationResult) -> Path:
        path = self.app_root / "cases" / f"{result.simulation_case.slug}.json"
        payload = dataclass_to_dict(result.simulation_case)
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        self.repository.upsert_case(result.simulation_case)
        return path
