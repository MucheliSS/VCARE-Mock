from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from ..models import (
    CaseNode,
    CheckpointAssessment,
    EvaluationEvent,
    GeneratedTurn,
    PromptUsage,
    RetrievedChunk,
)


def iso_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def estimate_tokens(text: str) -> int:
    return max(1, len(text.split()) * 2)


def contains_direct_answer(text: str) -> bool:
    return bool(
        re.search(
            r"\b(start|prescribe|switch to|give|use)\b.{0,40}\b(cef\w*|amox\w*|piper\w*|mero\w*|azithro\w*|levo\w*|antibiotic\w*)\b",
            text,
            flags=re.IGNORECASE,
        )
    )


def fail_closed_message() -> str:
    return (
        "Local evidence is not strong enough to support another safe scaffold without becoming too directive. "
        "Pause here, review the local guidance, and discuss the plan with a supervisor."
    )


def sanitize_generated_turn(turn: GeneratedTurn, retrieved_chunks: list[RetrievedChunk]) -> GeneratedTurn:
    if not retrieved_chunks:
        return GeneratedTurn(
            body=fail_closed_message(),
            turn_type="evidence_summary",
            scaffold_level="evidence_summary",
            safety_outcome="failed_closed",
            usage=turn.usage,
        )
    if contains_direct_answer(turn.body):
        return GeneratedTurn(
            body=fail_closed_message(),
            turn_type="evidence_summary",
            scaffold_level="evidence_summary",
            safety_outcome="blocked_direct_answer",
            usage=turn.usage,
        )
    return turn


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


def _validate_action(action: str) -> str:
    allowed = {"socratic_1", "socratic_2", "hint_or_evidence", "close_node"}
    return action if action in allowed else "hint_or_evidence"


def _validate_turn_type(turn_type: str) -> str:
    allowed = {"socratic_prompt", "hint", "evidence_summary"}
    return turn_type if turn_type in allowed else "evidence_summary"


def _validate_scaffold_level(level: str) -> str:
    allowed = {"socratic_1", "socratic_2", "hint", "evidence_summary"}
    return level if level in allowed else "evidence_summary"


class LLMProvider(ABC):
    @abstractmethod
    def evaluate_turn(
        self,
        session_id: str,
        node: CaseNode,
        learner_text: str,
        retrieved_chunks: list[RetrievedChunk],
        prompt_version: str,
        prior_system_turns: int,
    ) -> EvaluationEvent:
        raise NotImplementedError

    @abstractmethod
    def generate_scaffold(
        self,
        session_id: str,
        node: CaseNode,
        learner_text: str,
        retrieved_chunks: list[RetrievedChunk],
        evaluation_event: EvaluationEvent,
        prompt_version: str,
    ) -> GeneratedTurn:
        raise NotImplementedError


def _keyword_hits(text: str, keywords: list[str]) -> list[str]:
    lower = text.lower()
    return [keyword for keyword in keywords if keyword.lower() in lower]


def _build_assessments(node: CaseNode, learner_text: str) -> tuple[list[CheckpointAssessment], list[str]]:
    assessments: list[CheckpointAssessment] = []
    missing_ids: list[str] = []
    for checkpoint in node.checkpoints:
        hits = _keyword_hits(learner_text, checkpoint.keywords)
        matched = bool(hits)
        assessments.append(
            CheckpointAssessment(
                checkpoint_id=checkpoint.id,
                matched=matched,
                matched_keywords=hits,
                importance=checkpoint.importance,
                rubric_dimension_id=checkpoint.rubric_dimension_id,
            )
        )
        if not matched:
            missing_ids.append(checkpoint.id)
    return assessments, missing_ids


def _recommended_action(prior_system_turns: int, core_coverage: float) -> str:
    if prior_system_turns >= 3 or core_coverage >= 0.99:
        return "close_node"
    if prior_system_turns == 0:
        return "socratic_1"
    if prior_system_turns == 1:
        return "socratic_2"
    return "hint_or_evidence"


class MockLLMProvider(LLMProvider):
    def __init__(self, evaluator_model_id: str = "mock-evaluator", writer_model_id: str = "mock-writer") -> None:
        self.evaluator_model_id = evaluator_model_id
        self.writer_model_id = writer_model_id

    def evaluate_turn(
        self,
        session_id: str,
        node: CaseNode,
        learner_text: str,
        retrieved_chunks: list[RetrievedChunk],
        prompt_version: str,
        prior_system_turns: int,
    ) -> EvaluationEvent:
        del session_id
        start = time.perf_counter()
        assessments, missing_ids = _build_assessments(node, learner_text)
        core_assessments = [item for item in assessments if item.importance == "core"]
        matched_core = len([item for item in core_assessments if item.matched])
        total_core = len(core_assessments) or 1
        core_coverage = matched_core / total_core
        action = _recommended_action(prior_system_turns, core_coverage)
        confidence = 0.2 + (core_coverage * 0.55) + (0.15 if retrieved_chunks else 0.0)
        latency_ms = int((time.perf_counter() - start) * 1000) + 20
        payload = {
            "missing_checkpoint_ids": missing_ids,
            "confidence": round(confidence, 3),
            "recommended_action": action,
            "safety_flag": not retrieved_chunks or confidence < 0.35,
        }
        return EvaluationEvent(
            id=str(uuid4()),
            session_id="",
            node_id=node.id,
            learner_turn_id="",
            prompt_version=prompt_version,
            model_id=self.evaluator_model_id,
            checkpoint_assessments=assessments,
            missing_checkpoint_ids=missing_ids,
            confidence=round(confidence, 3),
            recommended_action=_validate_action(action),
            safety_flag=bool(payload["safety_flag"]),
            raw_payload=payload,
            latency_ms=latency_ms,
            prompt_tokens=estimate_tokens(learner_text),
            completion_tokens=estimate_tokens(json.dumps(payload)),
            created_at=iso_now(),
        )

    def generate_scaffold(
        self,
        session_id: str,
        node: CaseNode,
        learner_text: str,
        retrieved_chunks: list[RetrievedChunk],
        evaluation_event: EvaluationEvent,
        prompt_version: str,
    ) -> GeneratedTurn:
        del session_id, learner_text, prompt_version
        start = time.perf_counter()
        usage = PromptUsage(self.writer_model_id, int((time.perf_counter() - start) * 1000) + 20, 80, 24)
        if evaluation_event.safety_flag or not retrieved_chunks:
            return GeneratedTurn(
                body=fail_closed_message(),
                turn_type="evidence_summary",
                scaffold_level="evidence_summary",
                safety_outcome="failed_closed",
                usage=usage,
            )

        citation = f" [Source: {retrieved_chunks[0].citation}]"
        if evaluation_event.recommended_action == "socratic_1":
            body = f"{node.socratic_prompts[0]}{citation}"
            return GeneratedTurn(body=body, turn_type="socratic_prompt", scaffold_level="socratic_1", safety_outcome="grounded", usage=usage)
        if evaluation_event.recommended_action == "socratic_2":
            prompt_index = min(1, len(node.socratic_prompts) - 1)
            body = f"{node.socratic_prompts[prompt_index]}{citation}"
            return GeneratedTurn(body=body, turn_type="socratic_prompt", scaffold_level="socratic_2", safety_outcome="grounded", usage=usage)
        if len(evaluation_event.missing_checkpoint_ids) > 1:
            body = f"{node.hint_ladder[0].prompt_template}{citation}"
            return GeneratedTurn(body=body, turn_type="hint", scaffold_level="hint", safety_outcome="grounded", usage=usage)
        body = f"{node.hint_ladder[1].prompt_template} {retrieved_chunks[0].excerpt}{citation}"
        return GeneratedTurn(body=body, turn_type="evidence_summary", scaffold_level="evidence_summary", safety_outcome="grounded", usage=usage)


class APIChatLLMProvider(LLMProvider):
    def __init__(
        self,
        api_key: str,
        base_url: str,
        evaluator_model_id: str,
        writer_model_id: str,
        app_title: str,
        site_url: str | None = None,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.evaluator_model_id = evaluator_model_id
        self.writer_model_id = writer_model_id
        self.app_title = app_title
        self.site_url = site_url

    def _post(self, model_id: str, messages: list[dict[str, str]], temperature: float = 0.1) -> dict[str, Any]:
        payload = {
            "model": model_id,
            "messages": messages,
            "temperature": temperature,
        }
        request = urllib.request.Request(
            url=f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            method="POST",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": self.site_url or "https://example.local/vcare-sg",
                "X-Title": self.app_title,
            },
        )
        with urllib.request.urlopen(request, timeout=45) as response:
            return json.loads(response.read().decode("utf-8"))

    def evaluate_turn(
        self,
        session_id: str,
        node: CaseNode,
        learner_text: str,
        retrieved_chunks: list[RetrievedChunk],
        prompt_version: str,
        prior_system_turns: int,
    ) -> EvaluationEvent:
        evidence_block = "\n".join(f"- {item.title}: {item.excerpt} ({item.citation})" for item in retrieved_chunks) or "- No confident retrievals available."
        checkpoint_block = "\n".join(
            f"- {checkpoint.id}: {checkpoint.label} | keywords={', '.join(checkpoint.keywords)}"
            for checkpoint in node.checkpoints
        )
        messages = [
            {
                "role": "system",
                "content": (
                    "You are the hidden evaluator for a clinical reasoning scaffold. "
                    "Return JSON only with keys missing_checkpoint_ids, confidence, recommended_action, safety_flag. "
                    "recommended_action must be one of socratic_1, socratic_2, hint_or_evidence, close_node. "
                    "Never provide treatment instructions."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"prompt_version={prompt_version}\n"
                    f"session_id={session_id}\n"
                    f"prior_system_turns={prior_system_turns}\n"
                    f"node_title={node.title}\n"
                    f"decision_prompt={node.decision_prompt}\n"
                    f"learner_text={learner_text}\n\n"
                    f"checkpoints:\n{checkpoint_block}\n\n"
                    f"retrieved_evidence:\n{evidence_block}"
                ),
            },
        ]
        assessments, fallback_missing = _build_assessments(node, learner_text)
        start = time.perf_counter()
        try:
            response = self._post(self.evaluator_model_id, messages)
            latency_ms = int((time.perf_counter() - start) * 1000)
            content = response["choices"][0]["message"]["content"]
            parsed = _extract_json(content)
        except (KeyError, json.JSONDecodeError, urllib.error.URLError, TimeoutError) as exc:
            raise RuntimeError(f"Live evaluator request failed: {exc}") from exc
        usage = response.get("usage", {})
        return EvaluationEvent(
            id=str(uuid4()),
            session_id="",
            node_id=node.id,
            learner_turn_id="",
            prompt_version=prompt_version,
            model_id=self.evaluator_model_id,
            checkpoint_assessments=assessments,
            missing_checkpoint_ids=[str(item) for item in parsed.get("missing_checkpoint_ids", fallback_missing)],
            confidence=float(parsed.get("confidence", 0.0)),
            recommended_action=_validate_action(str(parsed.get("recommended_action", "hint_or_evidence"))),
            safety_flag=bool(parsed.get("safety_flag", False)) or not retrieved_chunks,
            raw_payload=parsed,
            latency_ms=latency_ms,
            prompt_tokens=int(usage.get("prompt_tokens", estimate_tokens(learner_text))),
            completion_tokens=int(usage.get("completion_tokens", estimate_tokens(json.dumps(parsed)))),
            created_at=iso_now(),
        )

    def generate_scaffold(
        self,
        session_id: str,
        node: CaseNode,
        learner_text: str,
        retrieved_chunks: list[RetrievedChunk],
        evaluation_event: EvaluationEvent,
        prompt_version: str,
    ) -> GeneratedTurn:
        evidence_block = "\n".join(f"- {item.title}: {item.excerpt} ({item.citation})" for item in retrieved_chunks) or "- No confident retrievals available."
        messages = [
            {
                "role": "system",
                "content": (
                    "You write one bounded scaffold turn for a clinical reasoning learning tool. "
                    "Do not provide treatment instructions or direct clinical answers. "
                    "Return JSON only with keys body, turn_type, scaffold_level."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"prompt_version={prompt_version}\n"
                    f"session_id={session_id}\n"
                    f"node_title={node.title}\n"
                    f"decision_prompt={node.decision_prompt}\n"
                    f"learner_text={learner_text}\n"
                    f"recommended_action={evaluation_event.recommended_action}\n"
                    f"missing_checkpoint_ids={', '.join(evaluation_event.missing_checkpoint_ids)}\n\n"
                    f"retrieved_evidence:\n{evidence_block}"
                ),
            },
        ]
        start = time.perf_counter()
        try:
            response = self._post(self.writer_model_id, messages)
            latency_ms = int((time.perf_counter() - start) * 1000)
            content = response["choices"][0]["message"]["content"]
            parsed = _extract_json(content)
        except (KeyError, json.JSONDecodeError, urllib.error.URLError, TimeoutError) as exc:
            raise RuntimeError(f"Live writer request failed: {exc}") from exc
        usage = response.get("usage", {})
        generated = GeneratedTurn(
            body=str(parsed.get("body", "")).strip(),
            turn_type=_validate_turn_type(str(parsed.get("turn_type", "evidence_summary"))),
            scaffold_level=_validate_scaffold_level(str(parsed.get("scaffold_level", "evidence_summary"))),
            safety_outcome="grounded",
            usage=PromptUsage(
                model_id=self.writer_model_id,
                latency_ms=latency_ms,
                prompt_tokens=int(usage.get("prompt_tokens", estimate_tokens(node.decision_prompt))),
                completion_tokens=int(usage.get("completion_tokens", estimate_tokens(str(parsed.get("body", ""))))),
            ),
        )
        return sanitize_generated_turn(generated, retrieved_chunks)


class HybridLLMProvider(LLMProvider):
    def __init__(self, primary: LLMProvider | None, fallback: LLMProvider) -> None:
        self.primary = primary
        self.fallback = fallback

    def evaluate_turn(
        self,
        session_id: str,
        node: CaseNode,
        learner_text: str,
        retrieved_chunks: list[RetrievedChunk],
        prompt_version: str,
        prior_system_turns: int,
    ) -> EvaluationEvent:
        provider = self.primary or self.fallback
        try:
            event = provider.evaluate_turn(session_id, node, learner_text, retrieved_chunks, prompt_version, prior_system_turns)
        except Exception:
            event = self.fallback.evaluate_turn(session_id, node, learner_text, retrieved_chunks, prompt_version, prior_system_turns)
        event.session_id = session_id
        return event

    def generate_scaffold(
        self,
        session_id: str,
        node: CaseNode,
        learner_text: str,
        retrieved_chunks: list[RetrievedChunk],
        evaluation_event: EvaluationEvent,
        prompt_version: str,
    ) -> GeneratedTurn:
        provider = self.primary or self.fallback
        try:
            generated = provider.generate_scaffold(session_id, node, learner_text, retrieved_chunks, evaluation_event, prompt_version)
        except Exception:
            generated = self.fallback.generate_scaffold(session_id, node, learner_text, retrieved_chunks, evaluation_event, prompt_version)
        return sanitize_generated_turn(generated, retrieved_chunks)
