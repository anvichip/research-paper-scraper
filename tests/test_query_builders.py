import unittest

from models.search_profile import SearchProfile
from utils.query_builders import build_arxiv_queries, build_dblp_queries


class QueryBuilderTests(unittest.TestCase):
    def setUp(self):
        self.profile = SearchProfile.default()

    def test_arxiv_queries_are_fielded_and_never_use_bare_rl(self):
        queries = build_arxiv_queries(self.profile)

        self.assertTrue(queries)
        self.assertTrue(any("cat:cs.CL" in query for query in queries))

        for query in queries:
            self.assertIn("ti:", query)
            self.assertIn("abs:", query)
            self.assertNotRegex(query, r"\bRL\b")

    def test_dblp_queries_are_narrow_exact_word_queries(self):
        queries = build_dblp_queries(self.profile)

        self.assertTrue(queries)
        self.assertTrue(any("language$ model$" in query for query in queries))

        for query in queries:
            self.assertIn("$", query)
            self.assertNotRegex(query, r"\bRL\b")

    def test_keyword_profile_ignores_bare_rl_and_maps_rpt(self):
        profile = SearchProfile.from_keywords(
            [
                "Reinforcement Learning in LLMs",
                "In-context Reinforcement Learning",
                "Reinforcement Learning Fine-tuning",
                "Reinforcement Pre-Training",
                "RPT",
                "RL",
            ]
        )

        arxiv_queries = build_arxiv_queries(profile)
        dblp_queries = build_dblp_queries(profile)

        self.assertTrue(any("reinforcement pre-training" in query for query in arxiv_queries))
        self.assertTrue(any("in-context reinforcement learning" in query for query in arxiv_queries))
        self.assertTrue(any("fine-tuning" in query for query in arxiv_queries))
        self.assertFalse(any(' ti:RL ' in f" {query} " or ' abs:RL ' in f" {query} " for query in arxiv_queries))
        self.assertTrue(any("reinforcement$ pre-training$ language$ model$" in query for query in dblp_queries))


if __name__ == "__main__":
    unittest.main()
