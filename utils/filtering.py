from __future__ import annotations

import re

from models.paper import Paper
from models.search_profile import SearchProfile


EXACT_PHRASE_WEIGHTS = {
    "rlhf": 7,
    "rlaif": 7,
    "dpo": 6,
    "grpo": 6,
    "ppo": 5,
    "ilql": 6,
    "reward model": 4,
    "reinforcement pre training": 7,
    "reinforcement pre-training": 7,
    "in context reinforcement learning": 7,
    "in-context reinforcement learning": 7,
    "preference optimization": 5,
}


def normalize_text(text: str) -> str:
    text = (text or "").lower()
    text = re.sub(r"[^\w\s]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def match_terms(text: str, terms: tuple[str, ...]) -> list[str]:
    normalized_text = normalize_text(text)
    matches = []

    for term in terms:
        normalized_term = normalize_text(term)
        if not normalized_term:
            continue

        if re.search(rf"\b{re.escape(normalized_term)}\b", normalized_text):
            matches.append(term)

    return matches


def _append_reason(reasons: list[str], label: str, values: list[str]) -> None:
    if values:
        reasons.append(f"{label}={', '.join(values)}")


def evaluate_paper(paper: Paper, profile: SearchProfile) -> Paper:
    paper.match_reasons = []
    paper.match_score = 0
    paper.rejection_reason = None

    title = paper.title or ""
    abstract = paper.abstract or ""
    combined_text = " ".join(part for part in [title, abstract] if part).strip()
    venue_text = paper.venue or ""

    title_llm = match_terms(title, profile.llm_terms)
    abstract_llm = match_terms(abstract, profile.llm_terms)
    title_rl = match_terms(title, profile.rl_terms)
    abstract_rl = match_terms(abstract, profile.rl_terms)
    title_training = match_terms(title, profile.training_terms)
    abstract_training = match_terms(abstract, profile.training_terms)
    exclusion_hits = match_terms(combined_text, profile.exclusion_terms)

    llm_hits = title_llm + abstract_llm
    rl_hits = title_rl + abstract_rl
    training_hits = title_training + abstract_training

    if paper.year is None:
        paper.rejection_reason = "Missing publication year"
        return paper

    if paper.year < profile.year_min:
        paper.rejection_reason = f"Published before {profile.year_min}"
        return paper

    if not abstract.strip():
        if not title_llm or not title_rl:
            paper.rejection_reason = "Title-only record missing LLM or RL evidence"
            return paper
    else:
        if not llm_hits or not rl_hits:
            paper.rejection_reason = "Missing LLM or RL evidence"
            return paper

    normalized_combined = normalize_text(combined_text)
    phrase_hits = [
        phrase
        for phrase in profile.exact_phrase_bonus_terms
        if re.search(rf"\b{re.escape(normalize_text(phrase))}\b", normalized_combined)
    ]

    if not training_hits and not phrase_hits:
        paper.rejection_reason = "Missing training-mode evidence"
        return paper

    strong_llm_evidence = bool(
        match_terms(title, ("large language model", "llm", "llms"))
        or len(llm_hits) >= 2
    )

    if exclusion_hits and not strong_llm_evidence:
        paper.rejection_reason = "Off-domain exclusion terms without strong LLM evidence"
        return paper

    score = 0
    score += 6 * len(title_llm)
    score += 6 * len(title_rl)
    score += 5 * len(title_training)
    score += 3 * len(abstract_llm)
    score += 3 * len(abstract_rl)
    score += 2 * len(abstract_training)

    if title_llm and title_rl:
        score += 2

    if title_llm and title_rl and title_training:
        score += 4

    for phrase in phrase_hits:
        score += EXACT_PHRASE_WEIGHTS.get(normalize_text(phrase), 0)

    if paper.year >= 2023:
        score += 2

    if match_terms(venue_text, profile.venue_keywords):
        score += 2

    if exclusion_hits:
        score -= 4 * len(exclusion_hits)

    threshold = profile.title_only_threshold if not abstract.strip() else profile.fulltext_threshold
    if score < threshold:
        paper.match_score = score
        _append_reason(paper.match_reasons, "title_llm", title_llm)
        _append_reason(paper.match_reasons, "abstract_llm", abstract_llm)
        _append_reason(paper.match_reasons, "title_rl", title_rl)
        _append_reason(paper.match_reasons, "abstract_rl", abstract_rl)
        _append_reason(paper.match_reasons, "training", training_hits)
        _append_reason(paper.match_reasons, "phrases", phrase_hits)
        _append_reason(paper.match_reasons, "exclusions", exclusion_hits)
        paper.rejection_reason = f"Low match score ({score} < {threshold})"
        return paper

    paper.match_score = score
    _append_reason(paper.match_reasons, "title_llm", title_llm)
    _append_reason(paper.match_reasons, "abstract_llm", abstract_llm)
    _append_reason(paper.match_reasons, "title_rl", title_rl)
    _append_reason(paper.match_reasons, "abstract_rl", abstract_rl)
    _append_reason(paper.match_reasons, "training", training_hits)
    _append_reason(paper.match_reasons, "phrases", phrase_hits)
    _append_reason(paper.match_reasons, "exclusions", exclusion_hits)

    if paper.year >= 2023:
        paper.match_reasons.append("recent>=2023")

    venue_hits = match_terms(venue_text, profile.venue_keywords)
    if venue_hits:
        paper.match_reasons.append(f"venue={', '.join(venue_hits)}")

    return paper


def score_and_filter_papers(
    papers: list[Paper],
    profile: SearchProfile,
) -> tuple[list[Paper], list[Paper]]:
    filtered = []
    rejected = []

    for paper in papers:
        evaluated = evaluate_paper(paper, profile)
        if evaluated.rejection_reason:
            rejected.append(evaluated)
        else:
            filtered.append(evaluated)

    filtered.sort(
        key=lambda paper: (
            -(paper.match_score or 0),
            -(paper.citation_count or 0),
            -(paper.year or 0),
            paper.title.lower(),
        )
    )
    rejected.sort(
        key=lambda paper: (
            -(paper.match_score or 0),
            -(paper.year or 0),
            paper.title.lower(),
        )
    )

    return filtered, rejected
