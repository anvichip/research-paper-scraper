from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SearchProfile:
    name: str
    year_min: int
    llm_terms: tuple[str, ...]
    rl_terms: tuple[str, ...]
    training_terms: tuple[str, ...]
    exclusion_terms: tuple[str, ...]
    exact_phrase_bonus_terms: tuple[str, ...]
    venue_keywords: tuple[str, ...]
    seed_keywords: tuple[str, ...] = ()
    primary_sources: tuple[str, ...] = ("arxiv", "dblp")
    noisy_sources: tuple[str, ...] = ("google_scholar", "researchgate")
    fulltext_threshold: int = 12
    title_only_threshold: int = 16

    @classmethod
    def default(cls) -> "SearchProfile":
        return cls(
            name="rl_for_llm_training",
            year_min=2020,
            llm_terms=(
                "large language model",
                "large language models",
                "language model",
                "language models",
                "llm",
                "llms",
            ),
            rl_terms=(
                "reinforcement learning",
                "rlhf",
                "rlaif",
                "ppo",
                "dpo",
                "grpo",
                "ilql",
                "preference optimization",
            ),
            training_terms=(
                "fine tuning",
                "fine-tuning",
                "instruction tuning",
                "post training",
                "post-training",
                "alignment",
                "pre training",
                "pre-training",
                "reinforcement pre training",
                "reinforcement pre-training",
                "in context reinforcement learning",
                "in-context reinforcement learning",
            ),
            exclusion_terms=(
                "robotics",
                "control",
                "trajectory",
                "wireless",
                "networking",
                "traffic",
                "portfolio",
                "energy",
                "hvac",
                "manufacturing",
                "games",
                "recommender",
            ),
            exact_phrase_bonus_terms=(
                "rlhf",
                "rlaif",
                "dpo",
                "grpo",
                "ppo",
                "ilql",
                "reward model",
                "reinforcement pre training",
                "reinforcement pre-training",
                "in context reinforcement learning",
                "in-context reinforcement learning",
                "preference optimization",
            ),
            venue_keywords=(
                "neurips",
                "iclr",
                "icml",
                "acl",
                "emnlp",
                "naacl",
                "tacl",
                "coling",
                "aaai",
                "findings of acl",
            ),
        )

    @classmethod
    def from_keywords(
        cls,
        keywords: list[str] | tuple[str, ...],
        year_min: int = 2020,
    ) -> "SearchProfile":
        base = cls.default()
        cleaned_keywords = tuple(keyword.strip() for keyword in keywords if keyword.strip())
        return cls(
            name="rl_for_llm_training_keywords",
            year_min=year_min,
            llm_terms=base.llm_terms,
            rl_terms=base.rl_terms,
            training_terms=base.training_terms,
            exclusion_terms=base.exclusion_terms,
            exact_phrase_bonus_terms=base.exact_phrase_bonus_terms,
            venue_keywords=base.venue_keywords,
            seed_keywords=cleaned_keywords,
            primary_sources=base.primary_sources,
            noisy_sources=base.noisy_sources,
            fulltext_threshold=base.fulltext_threshold,
            title_only_threshold=base.title_only_threshold,
        )
