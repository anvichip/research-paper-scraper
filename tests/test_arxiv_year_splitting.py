import unittest
from unittest.mock import patch

from main import run_pipeline, split_arxiv_query_by_year
from scrapers.arxiv import ArxivScraper, _TimeoutSession


class SplitArxivQueryByYearTests(unittest.TestCase):
    def test_splits_partial_date_range_into_calendar_years(self):
        query = 'abs:"reinforcement learning" AND submittedDate:[202001010000 TO 202612202359]'

        yearly_queries = split_arxiv_query_by_year(query)

        self.assertEqual(len(yearly_queries), 7)
        self.assertIn("submittedDate:[202001010000 TO 202012312359]", yearly_queries[0])
        self.assertIn("submittedDate:[202601010000 TO 202612202359]", yearly_queries[-1])

    def test_rejects_missing_or_multiple_date_ranges(self):
        with self.assertRaisesRegex(ValueError, "exactly one"):
            split_arxiv_query_by_year('abs:"reinforcement learning"')
        with self.assertRaisesRegex(ValueError, "exactly one"):
            split_arxiv_query_by_year(
                "submittedDate:[202001010000 TO 202012312359] "
                "AND submittedDate:[202101010000 TO 202112312359]"
            )

    def test_pipeline_logs_each_year_with_requested_cap(self):
        class FakeScraper:
            def search(self, query):
                return [object()] * 50

        search_log = []
        with patch("main.load_scraper", return_value=FakeScraper()):
            run_pipeline(
                ['abs:"reinforcement learning" AND submittedDate:[202001010000 TO 202212312359]'],
                ["arxiv"],
                search_log=search_log,
                source_options={"arxiv": {"limit": 50}},
                arxiv_yearly=True,
            )

        self.assertEqual(len(search_log), 3)
        self.assertTrue(all(entry["limit_reached"] for entry in search_log))
        self.assertEqual(
            [entry["requested_limit"] for entry in search_log],
            [50, 50, 50],
        )


class ArxivTimeoutSessionTests(unittest.TestCase):
    def test_sets_default_request_timeout(self):
        with patch("requests.Session.request", return_value=object()) as request:
            _TimeoutSession(30).get("https://example.test")

        self.assertEqual(request.call_args.kwargs["timeout"], 30)

    def test_uses_configured_request_timeout(self):
        with patch("requests.Session.request", return_value=object()) as request:
            _TimeoutSession(60).get("https://example.test")

        self.assertEqual(request.call_args.kwargs["timeout"], 60)

    def test_client_page_size_respects_requested_cap(self):
        with patch("scrapers.arxiv.arxiv.Client") as client:
            ArxivScraper(limit=50)

        client.assert_called_once_with(page_size=50, delay_seconds=5)

    def test_large_cap_uses_bounded_page_size(self):
        with patch("scrapers.arxiv.arxiv.Client") as client:
            ArxivScraper(limit=200)

        client.assert_called_once_with(page_size=100, delay_seconds=5)


if __name__ == "__main__":
    unittest.main()
