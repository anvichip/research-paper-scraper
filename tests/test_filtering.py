import unittest

from models.paper import Paper
from models.search_profile import SearchProfile
from utils.filtering import evaluate_paper


class FilteringTests(unittest.TestCase):
    def setUp(self):
        self.profile = SearchProfile.default()

    def test_on_topic_paper_survives_scoring(self):
        paper = Paper(
            title="RLHF Fine-Tuning for Large Language Models",
            authors=["A. Researcher"],
            abstract=(
                "We study reinforcement learning from human feedback for large "
                "language model alignment and post-training."
            ),
            source="arxiv",
            url="https://example.com/paper",
            year=2024,
            venue="NeurIPS",
        )

        evaluated = evaluate_paper(paper, self.profile)
        self.assertIsNone(evaluated.rejection_reason)
        self.assertGreaterEqual(evaluated.match_score or 0, self.profile.fulltext_threshold)

    def test_off_domain_control_paper_is_rejected(self):
        paper = Paper(
            title="Reinforcement Learning for Traffic Signal Control",
            authors=["B. Researcher"],
            abstract="We optimize signal timing with deep reinforcement learning.",
            source="dblp",
            url="https://example.com/off-topic",
            year=2024,
        )

        evaluated = evaluate_paper(paper, self.profile)
        self.assertIsNotNone(evaluated.rejection_reason)


if __name__ == "__main__":
    unittest.main()
