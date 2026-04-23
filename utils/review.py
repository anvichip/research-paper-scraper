from __future__ import annotations

import json
import re
from dataclasses import dataclass

import requests

from models.paper import Paper
from models.search_profile import SearchProfile
from utils.filtering import normalize_text


REVIEW_TRIGGER_TERMS = (
    "recommendation",
    "remote sensing",
    "autonomous driving",
    "text to speech",
    "text-to-speech",
    "student performance",
    "student",
    "education",
    "educational",
    "radiology",
    "medicine",
    "medical",
    "healthcare",
    "privacy preserving",
    "privacy-preserving",
    "query rewriting",
    "rewriting",
    "recipe",
    "recipes",
    "ingredient",
    "e commerce",
    "e-commerce",
    "smart contract",
    "vulnerability",
    "molecule",
    "molecular",
    "multimodal",
    "vision language",
    "vision-language",
    "vision language action",
    "vla",
    "code optimization",
    "gpu optimization",
    "cuda optimization",
    "kernel optimization",
)

REVIEWABLE_REJECTION_PREFIXES = (
    "Missing training-mode evidence",
    "Missing LLM or RL evidence",
    "Title-only record missing LLM or RL evidence",
    "Off-domain exclusion terms without strong LLM evidence",
    "Low match score",
)


@dataclass
class ReviewResult:
    decision: str
    reason: str


class OllamaPaperReviewer:
    def __init__(
        self,
        model: str,
        host: str = "http://127.0.0.1:11434",
        timeout: int = 180,
    ):
        self.model = model
        self.host = host.rstrip("/")
        self.timeout = timeout
        self._cache: dict[tuple[str, str, str], ReviewResult] = {}

    def review(
        self,
        paper: Paper,
        initial_bucket: str,
        profile: SearchProfile,
    ) -> ReviewResult:
        cache_key = (paper.title, paper.abstract, initial_bucket)
        if cache_key in self._cache:
            return self._cache[cache_key]

        system_prompt = (
            "You are reviewing candidate papers for a scraper focused on GENERAL "
            "reinforcement-learning-based methods for large language model training, "
            "post-training, alignment, fine-tuning, in-context RL, or reinforcement "
            "pre-training. KEEP only if the paper's main contribution is a general "
            "method, benchmark, survey, algorithm, or analysis for LLM training or "
            "alignment with RL, RLHF, RLAIF, PPO, DPO, GRPO, ILQL, preference "
            "optimization, or reinforcement pre-training. REJECT domain-specific "
            "application papers even when they fine-tune or align an LLM with these "
            "methods. Reject papers about recommendation, autonomous driving, remote "
            "sensing, education, radiology, privacy rewriting, molecule generation, "
            "smart contracts, GPU/code optimization, text-to-speech, multimodal/VLM/"
            "VLA systems, or other downstream applications. When unsure, prefer "
            "REJECT for domain applications and KEEP only for general-purpose LLM "
            "training/alignment contributions. Return strict JSON with keys decision "
            "and reason only."
        )
        user_prompt = (
            f"Initial bucket: {initial_bucket}\n"
            f"Target year cutoff: {profile.year_min}\n"
            f"Title: {paper.title}\n"
            f"Year: {paper.year}\n"
            f"Source: {paper.source}\n"
            f"Venue: {paper.venue or ''}\n"
            f"Rule score: {paper.match_score}\n"
            f"Rule reasons: {'; '.join(paper.match_reasons)}\n"
            f"Rule rejection reason: {paper.rejection_reason or ''}\n"
            f"Abstract: {paper.abstract[:1800]}\n"
        )

        payload = {
            "model": self.model,
            "stream": False,
            "format": "json",
            "options": {
                "temperature": 0,
                "num_predict": 120,
            },
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }

        response = requests.post(
            f"{self.host}/api/chat",
            json=payload,
            timeout=self.timeout,
        )
        response.raise_for_status()
        body = response.json()
        result = self._parse_result(body.get("message", {}).get("content", ""))
        self._cache[cache_key] = result
        return result

    def _parse_result(self, content: str) -> ReviewResult:
        content = (content or "").strip()

        try:
            data = json.loads(content)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", content, re.DOTALL)
            if match:
                data = json.loads(match.group(0))
            else:
                upper = content.upper()
                if "REJECT" in upper:
                    return ReviewResult(decision="REJECT", reason="Model returned plain REJECT")
                if "KEEP" in upper:
                    return ReviewResult(decision="KEEP", reason="Model returned plain KEEP")
                raise ValueError(f"Could not parse reviewer output: {content}")

        decision = str(data.get("decision", "")).strip().upper()
        if decision not in {"KEEP", "REJECT"}:
            raise ValueError(f"Unsupported review decision: {decision}")

        reason = str(data.get("reason", "")).strip()
        return ReviewResult(decision=decision, reason=reason or "No reason provided")


def _sort_papers(papers: list[Paper], rejected: bool = False) -> list[Paper]:
    papers.sort(
        key=lambda paper: (
            -(paper.match_score or 0),
            -(paper.citation_count or 0) if not rejected else -(paper.year or 0),
            -(paper.year or 0) if not rejected else paper.title.lower(),
            paper.title.lower(),
        )
    )
    return papers


def _needs_review(
    paper: Paper,
    initial_bucket: str,
    profile: SearchProfile,
    options: dict,
) -> bool:
    if paper.year is None or paper.year < profile.year_min:
        return False

    combined_text = normalize_text(
        " ".join(
            part
            for part in [paper.title, paper.abstract, paper.venue or ""]
            if part
        )
    )

    if initial_bucket == "filtered":
        if not paper.abstract.strip():
            return True

        if (paper.match_score or 0) <= options.get("ollama_review_accept_score_max", 35):
            return True

        return any(term in combined_text for term in REVIEW_TRIGGER_TERMS)

    rejection_reason = paper.rejection_reason or ""
    return rejection_reason.startswith(REVIEWABLE_REJECTION_PREFIXES)


def review_with_model(
    filtered_papers: list[Paper],
    rejected_papers: list[Paper],
    profile: SearchProfile,
    reviewer,
    options: dict | None = None,
) -> tuple[list[Paper], list[Paper]]:
    options = options or {}
    next_filtered: list[Paper] = []
    next_rejected: list[Paper] = []

    for paper in filtered_papers:
        if not _needs_review(paper, "filtered", profile, options):
            next_filtered.append(paper)
            continue

        try:
            result = reviewer.review(paper, "filtered", profile)
        except Exception as exc:
            paper.review_model = getattr(reviewer, "model", reviewer.__class__.__name__)
            paper.review_decision = "ERROR"
            paper.review_reason = str(exc)
            next_filtered.append(paper)
            continue

        paper.review_model = getattr(reviewer, "model", reviewer.__class__.__name__)
        paper.review_decision = result.decision
        paper.review_reason = result.reason

        if result.decision == "REJECT":
            paper.rejection_reason = f"Rejected by {paper.review_model}: {result.reason}"
            next_rejected.append(paper)
        else:
            paper.match_reasons.append(f"review_keep={paper.review_model}")
            next_filtered.append(paper)

    for paper in rejected_papers:
        if not _needs_review(paper, "rejected", profile, options):
            next_rejected.append(paper)
            continue

        try:
            result = reviewer.review(paper, "rejected", profile)
        except Exception as exc:
            paper.review_model = getattr(reviewer, "model", reviewer.__class__.__name__)
            paper.review_decision = "ERROR"
            paper.review_reason = str(exc)
            next_rejected.append(paper)
            continue

        paper.review_model = getattr(reviewer, "model", reviewer.__class__.__name__)
        paper.review_decision = result.decision
        paper.review_reason = result.reason

        if result.decision == "KEEP":
            paper.rejection_reason = None
            paper.match_reasons.append(f"review_keep={paper.review_model}")
            next_filtered.append(paper)
        else:
            if not paper.rejection_reason:
                paper.rejection_reason = f"Rejected by {paper.review_model}: {result.reason}"
            next_rejected.append(paper)

    _sort_papers(next_filtered, rejected=False)
    _sort_papers(next_rejected, rejected=True)
    return next_filtered, next_rejected
