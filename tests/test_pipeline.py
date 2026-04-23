import unittest

import main
from models.paper import Paper
from models.search_profile import SearchProfile


class FakeScraper:
    def __init__(self, papers):
        self.papers = papers

    def search(self, profile, options=None):
        return list(self.papers)


class ErrorScraper:
    def search(self, profile, options=None):
        raise RuntimeError("blocked")


class FakeOpenAlexEnricher:
    def enrich(self, paper, profile):
        if paper.title == "Preference Optimization for Assistant Models":
            paper.abstract = (
                "We apply direct preference optimization to large language model "
                "alignment as a reinforcement learning style post-training method."
            )
            paper.venue = "ICLR"
        return paper


class FakeReviewer:
    model = "fake-reviewer"

    def review(self, paper, initial_bucket, profile):
        title = paper.title

        class Result:
            def __init__(self, decision, reason):
                self.decision = decision
                self.reason = reason

        if "Autonomous Driving" in title:
            return Result("REJECT", "Downstream application")

        if "Verifiable Context Rewards" in title:
            return Result("KEEP", "LLM RL post-training method")

        return Result("KEEP", "Looks on-topic")


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.profile = SearchProfile.default()

    def test_arxiv_result_with_strong_abstract_match_survives(self):
        arxiv_paper = Paper(
            title="Reinforcement Learning Fine-Tuning of Large Language Models",
            authors=["A. Author"],
            abstract=(
                "We use reinforcement learning and RLHF for large language model "
                "alignment during post-training."
            ),
            source="arxiv",
            url="https://example.com/arxiv",
            year=2024,
            raw_query="query",
        )

        results = main.run_pipeline(
            self.profile,
            sources=["arxiv"],
            options={
                "scrapers": {"arxiv": FakeScraper([arxiv_paper])},
                "save_outputs": False,
                "enrich": False,
            },
        )

        self.assertEqual(len(results["filtered"]), 1)
        self.assertEqual(len(results["rejected"]), 0)

    def test_title_only_generic_rl_dblp_result_is_rejected(self):
        dblp_paper = Paper(
            title="Reinforcement Learning for Traffic Signal Control",
            authors=["B. Author"],
            abstract="",
            source="dblp",
            url="https://example.com/dblp",
            year=2024,
            raw_query="query",
        )

        results = main.run_pipeline(
            self.profile,
            sources=["dblp"],
            options={
                "scrapers": {"dblp": FakeScraper([dblp_paper])},
                "save_outputs": False,
                "enrich": False,
            },
        )

        self.assertEqual(len(results["filtered"]), 0)
        self.assertEqual(len(results["rejected"]), 1)

    def test_openalex_enrichment_can_upgrade_weak_record(self):
        weak_paper = Paper(
            title="Preference Optimization for Assistant Models",
            authors=["C. Author"],
            abstract="",
            source="dblp",
            url="https://example.com/weak",
            year=2024,
            raw_query="query",
        )

        results = main.run_pipeline(
            self.profile,
            sources=["dblp"],
            options={
                "scrapers": {"dblp": FakeScraper([weak_paper])},
                "save_outputs": False,
                "enrichers": [FakeOpenAlexEnricher()],
            },
        )

        self.assertEqual(len(results["filtered"]), 1)
        self.assertEqual(results["filtered"][0].venue, "ICLR")

    def test_noisy_source_failures_do_not_fail_pipeline(self):
        results = main.run_pipeline(
            self.profile,
            sources=["google_scholar", "researchgate"],
            options={
                "scrapers": {
                    "google_scholar": ErrorScraper(),
                    "researchgate": FakeScraper([]),
                },
                "save_outputs": False,
                "enrich": False,
            },
        )

        self.assertEqual(results["raw"], [])
        self.assertEqual(results["filtered"], [])
        self.assertEqual(results["rejected"], [])

    def test_llm_reviewer_can_reject_borderline_accepted_paper(self):
        borderline_paper = Paper(
            title="Prompt-Driven Domain Adaptation for End-to-End Autonomous Driving via In-Context RL",
            authors=["A. Author"],
            abstract=(
                "Uses an LLM as part of autonomous driving with in-context reinforcement learning."
            ),
            source="arxiv",
            url="https://example.com/autonomous-driving",
            year=2025,
            match_score=26,
            match_reasons=["phrases=in-context reinforcement learning"],
        )

        results = main.run_pipeline(
            self.profile,
            sources=["arxiv"],
            options={
                "scrapers": {"arxiv": FakeScraper([borderline_paper])},
                "paper_reviewer": FakeReviewer(),
                "save_outputs": False,
                "enrich": False,
            },
        )

        self.assertEqual(len(results["filtered"]), 0)
        self.assertEqual(len(results["rejected"]), 1)
        self.assertEqual(results["rejected"][0].review_decision, "REJECT")

    def test_llm_reviewer_can_restore_borderline_rejected_paper(self):
        borderline_paper = Paper(
            title="LongRLVR: Long-Context Reinforcement Learning Requires Verifiable Context Rewards",
            authors=["A. Author"],
            abstract=(
                "RLVR improves large language models in long-context settings with "
                "verifiable context rewards."
            ),
            source="arxiv",
            url="https://example.com/longrlvr",
            year=2026,
        )

        results = main.run_pipeline(
            self.profile,
            sources=["arxiv"],
            options={
                "scrapers": {"arxiv": FakeScraper([borderline_paper])},
                "paper_reviewer": FakeReviewer(),
                "save_outputs": False,
                "enrich": False,
            },
        )

        self.assertEqual(len(results["filtered"]), 1)
        self.assertEqual(len(results["rejected"]), 0)
        self.assertEqual(results["filtered"][0].review_decision, "KEEP")


if __name__ == "__main__":
    unittest.main()
