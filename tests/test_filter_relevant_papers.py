import csv
import json
import ssl
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from filter_relevant_papers import (
    build_batches,
    create_ssl_context,
    filter_papers,
    parse_classification_response,
)


class FilterRelevantPapersTests(unittest.TestCase):
    def test_ssl_context_requires_certificate_verification(self):
        context = create_ssl_context()

        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)

    def test_build_batches_preserves_order_and_includes_final_partial_batch(self):
        rows = [{"id": str(index)} for index in range(5)]

        self.assertEqual(
            [[row["id"] for row in batch] for batch in build_batches(rows, 2)],
            [["0", "1"], ["2", "3"], ["4"]],
        )

    def test_parse_classification_response_requires_every_expected_id(self):
        response = json.dumps({
            "results": [{"id": "0", "relevant": True, "reason": "Directly studies RLHF."}]
        })

        with self.assertRaisesRegex(ValueError, "omitted paper ids"):
            parse_classification_response(response, ["0", "1"])

    def test_filter_papers_logs_batch_progress_and_final_counts(self):
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "papers.csv"
            output_path = Path(directory) / "relevant.csv"
            with input_path.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=["title", "abstract"])
                writer.writeheader()
                writer.writerow({"title": "RLHF for LLMs", "abstract": "Preference optimization."})

            with patch(
                "filter_relevant_papers.call_messages_api",
                return_value={
                    "0": {"relevant": True, "reason": "Directly studies RLHF."}
                },
            ), self.assertLogs("paper_screening", level="INFO") as captured:
                filter_papers(
                    input_path,
                    output_path,
                    api_key="test-key",
                    model="test-model",
                    batch_size=20,
                    max_tokens=256,
                    timeout=1,
                    retries=0,
                )

            self.assertTrue(any("Classified batch 1/1" in line for line in captured.output))
            self.assertTrue(any("Screening complete: kept 1 of 1" in line for line in captured.output))

    def test_filter_papers_writes_only_relevant_rows_with_reason(self):
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "papers.csv"
            output_path = Path(directory) / "relevant.csv"
            with input_path.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=["title", "abstract"])
                writer.writeheader()
                writer.writerows([
                    {"title": "RLHF for LLMs", "abstract": "A study of preference optimization."},
                    {"title": "Unrelated work", "abstract": "A different research area."},
                ])

            decisions = {
                "0": {"relevant": True, "reason": "Directly studies RLHF for LLMs."},
                "1": {"relevant": False, "reason": "No direct connection to the survey."},
            }
            with patch(
                "filter_relevant_papers.call_messages_api",
                return_value=decisions,
            ):
                total, relevant = filter_papers(
                    input_path,
                    output_path,
                    api_key="test-key",
                    model="test-model",
                    batch_size=20,
                    max_tokens=256,
                    timeout=1,
                    retries=0,
                )

            with output_path.open(newline="", encoding="utf-8") as stream:
                rows = list(csv.DictReader(stream))

            self.assertEqual((total, relevant), (2, 1))
            self.assertEqual([row["title"] for row in rows], ["RLHF for LLMs"])
            self.assertEqual(rows[0]["relevance_reason"], decisions["0"]["reason"])


if __name__ == "__main__":
    unittest.main()
