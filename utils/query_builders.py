from __future__ import annotations

from models.search_profile import SearchProfile


QUERY_GROUPS = {
    "general_rl": {
        "arxiv_rl": [
            "reinforcement learning",
            "policy optimization",
            "policy gradient",
            "offline reinforcement learning",
            "online reinforcement learning",
        ],
        "arxiv_training": [
            "fine-tuning",
            "post-training",
            "alignment",
            "instruction tuning",
            "supervised fine-tuning",
            "preference learning",
            "reward modeling",
            "policy learning",
            "policy optimization",
        ],
        "dblp": [
            "reinforcement$ learning$ language$ model$ fine-tuning$",
            "reinforcement$ learning$ language$ model$ post-training$",
            "reinforcement$ learning$ language$ model$ alignment$",
        ],
        "noisy": [
            '"reinforcement learning" "language model" "fine-tuning"',
            '"reinforcement learning" "language model" "post-training"',
        ],
    },
    "alignment_methods": {
        "arxiv_rl": [
            "RLHF", "RLAIF",
            "reinforcement learning from human feedback",
            "reinforcement learning from AI feedback",
            "DPO", "GRPO", "PPO", "ILQL",
            "IPO", "KTO", "ORPO", "RRHF", "RPO",
            "preference optimization",
            "preference learning",
            "preference modeling",
            "reward modeling",
            "policy optimization",
        ],
        "arxiv_training": [
            "alignment", "fine-tuning", "post-training",
            "instruction fine-tuning",
            "supervised fine-tuning",
            "alignment training",
            "post training optimization",
            "alignment optimization",
            "post training alignment",
            "policy fine-tuning",
            ],
        "dblp": [
            "RLHF$ language$ model$",
            "RLAIF$ language$ model$",
            "DPO$ language$ model$",
            "GRPO$ language$ model$",
            "PPO$ language$ model$",
            "ILQL$ language$ model$",
            "preference$ optimization$ language$ model$",
        ],
        "noisy": [
            '"RLHF" "large language model"',
            '"RLAIF" "large language model"',
            '"DPO" "large language model"',
            '"GRPO" "large language model"',
            '"PPO" "large language model"',
            '"ILQL" "large language model"',
            '"preference optimization" "large language model"',
        ],
    },
    "pretraining": {
        "arxiv_rl": [
        "reinforcement learning",
        "policy optimization"
        ],
        "arxiv_training": [
            "pre-training",
            "reinforcement pre-training",
            "continued pretraining",
            "continual pretraining",
            "domain adaptive pretraining",
            "task adaptive pretraining",
        ],

        "dblp": ["reinforcement$ pre-training$ language$ model$"],
        "noisy": ['"reinforcement pre-training" "language model"'],
    },
    "in_context": {
        "arxiv_rl": [
            "in-context reinforcement learning",
            "in-context learning",
            "few-shot learning",
            "zero-shot learning",
        ],
        "arxiv_training": [
            "in-context learning",
            "few-shot learning",
            "zero-shot learning",
        ],
        "dblp": ["in-context$ reinforcement$ learning$ language$ model$"],
        "noisy": ['"in-context reinforcement learning" "language model"'],
    },
}


def _unique_ordered(values: list[str]) -> list[str]:
    seen: set[str] = set()
    output: list[str] = []

    for value in values:
        if value not in seen:
            seen.add(value)
            output.append(value)

    return output


def _quote_phrase(term: str) -> str:
    if " " in term or "-" in term:
        return f'"{term}"'
    return term


def _arxiv_any_field(terms: list[str]) -> str:
    clauses = []
    for term in terms:
        quoted = _quote_phrase(term)
        clauses.append(f"ti:{quoted}")
        clauses.append(f"abs:{quoted}")
    return "(" + " OR ".join(clauses) + ")"


def _normalized_seed_keywords(profile: SearchProfile) -> list[str]:
    return [keyword.lower().strip() for keyword in profile.seed_keywords if keyword.strip()]


def _select_query_group_names(profile: SearchProfile) -> list[str]:
    seed_keywords = _normalized_seed_keywords(profile)

    if not seed_keywords:
        return list(QUERY_GROUPS.keys())

    group_names = []

    for keyword in seed_keywords:
        if keyword == "rl":
            continue

        if keyword == "rpt" or "pre-training" in keyword or "pre training" in keyword:
            group_names.append("pretraining")

        if "in-context" in keyword or "in context" in keyword:
            group_names.append("in_context")

        if "fine-tuning" in keyword or "fine tuning" in keyword:
            group_names.extend(["general_rl", "alignment_methods"])

        if "llm" in keyword or "language model" in keyword or "reinforcement learning in" in keyword:
            group_names.extend(["general_rl", "alignment_methods"])

    selected = _unique_ordered(group_names)
    return selected or list(QUERY_GROUPS.keys())


def build_arxiv_queries(profile: SearchProfile) -> list[str]:
    categories = "(cat:cs.CL OR cat:cs.AI OR cat:cs.LG)"
    llm_terms = ["large language model", "language model", "LLM"]
    queries = []

    for group_name in _select_query_group_names(profile):
        group = QUERY_GROUPS[group_name]
        queries.append(
            " AND ".join(
                [
                    categories,
                    _arxiv_any_field(llm_terms),
                    _arxiv_any_field(group["arxiv_rl"]),
                    _arxiv_any_field(group["arxiv_training"]),
                ]
            )
        )

    return _unique_ordered(queries)


def build_dblp_queries(profile: SearchProfile) -> list[str]:
    queries = []
    for group_name in _select_query_group_names(profile):
        queries.extend(QUERY_GROUPS[group_name]["dblp"])
    return _unique_ordered(queries)


def build_noisy_queries(profile: SearchProfile) -> list[str]:
    queries = []
    for group_name in _select_query_group_names(profile):
        queries.extend(QUERY_GROUPS[group_name]["noisy"])
    return _unique_ordered(queries)


def build_openalex_queries(profile: SearchProfile) -> list[str]:
    return build_noisy_queries(profile)
