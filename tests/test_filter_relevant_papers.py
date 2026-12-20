import csv
import io
import json
import ssl
import tempfile
import unittest
from http.client import RemoteDisconnected
from pathlib import Path
from unittest.mock import patch

from filter_relevant_papers import (
    build_batches,
    call_messages_api,
    classify_batch_with_fallback,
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

    def test_invalid_batch_response_is_retried_as_smaller_batches(self):
        papers = [{"id": str(index)} for index in range(4)]

        def classify(_api_key, _model, subset, **_options):
            if len(subset) > 1:
                raise ValueError("invalid JSON")
            paper_id = subset[0]["id"]
            return {
                paper_id: {"relevant": True, "reason": f"Paper {paper_id} is relevant."}
            }

        with patch(
            "filter_relevant_papers.call_messages_api",
            side_effect=classify,
        ), self.assertLogs("paper_screening", level="WARNING"):
            decisions = classify_batch_with_fallback(
                "test-key",
                "test-model",
                papers,
                max_tokens=256,
                timeout=1,
                retries=0,
            )

        self.assertEqual(set(decisions), {"0", "1", "2", "3"})

    def test_api_request_uses_json_schema_for_classifications(self):
        response_json = json.dumps({
            "stop_reason": "end_turn",
            "content": [{
                "type": "text",
                "text": json.dumps({
                    "results": [{
                        "id": "0",
                        "relevant": True,
                        "reason": "Directly studies RLHF.",
                    }]
                }),
            }],
        }).encode("utf-8")
        papers = [{"id": "0", "title": "RLHF", "abstract": "", "categories": ""}]

        with patch(
            "filter_relevant_papers.urlopen",
            return_value=io.BytesIO(response_json),
        ) as mocked_urlopen:
            result = call_messages_api(
                "test-key",
                "test-model",
                papers,
                max_tokens=256,
                timeout=1,
                retries=0,
            )

        request = mocked_urlopen.call_args.args[0]
        request_body = json.loads(request.data)
        self.assertEqual(result["0"]["relevant"], True)
        self.assertEqual(
            request_body["output_config"]["format"]["type"],
            "json_schema",
        )

    def test_api_retries_when_remote_disconnects_before_response(self):
        response_json = json.dumps({
            "stop_reason": "end_turn",
            "content": [{
                "type": "text",
                "text": json.dumps({
                    "results": [{
                        "id": "0",
                        "relevant": True,
                        "reason": "Directly studies RLHF.",
                    }]
                }),
            }],
        }).encode("utf-8")
        papers = [{"id": "0", "title": "RLHF", "abstract": "", "categories": ""}]

        with patch(
            "filter_relevant_papers.urlopen",
            side_effect=[
                RemoteDisconnected("Remote end closed connection without response"),
                io.BytesIO(response_json),
            ],
        ) as mocked_urlopen, patch("filter_relevant_papers.time.sleep") as sleep, self.assertLogs(
            "paper_screening", level="WARNING"
        ) as captured:
            result = call_messages_api(
                "test-key",
                "test-model",
                papers,
                max_tokens=256,
                timeout=1,
                retries=1,
            )

        self.assertEqual(mocked_urlopen.call_count, 2)
        sleep.assert_called_once_with(1)
        self.assertTrue(any("Retrying API request after connection error" in line for line in captured.output))
        self.assertTrue(result["0"]["relevant"])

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

    def test_filter_papers_resumes_from_saved_progress(self):
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "papers.csv"
            output_path = Path(directory) / "relevant.csv"
            progress_path = output_path.with_suffix(".progress.json")
            with input_path.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=["title", "abstract"])
                writer.writeheader()
                writer.writerows([
                    {"title": f"Paper {index}", "abstract": "Research abstract."}
                    for index in range(3)
                ])

            def fail_on_second_paper(_api_key, _model, papers, **_options):
                if papers[0]["id"] == "1":
                    raise RuntimeError("temporary API failure")
                return {
                    paper["id"]: {"relevant": True, "reason": "Relevant paper."}
                    for paper in papers
                }

            with patch(
                "filter_relevant_papers.call_messages_api",
                side_effect=fail_on_second_paper,
            ), self.assertLogs("paper_screening", level="ERROR"):
                with self.assertRaisesRegex(RuntimeError, "temporary API failure"):
                    filter_papers(
                        input_path,
                        output_path,
                        api_key="test-key",
                        model="test-model",
                        batch_size=1,
                        max_tokens=256,
                        timeout=1,
                        retries=0,
                    )

            self.assertTrue(progress_path.exists())
            resumed_ids = []

            def complete_remaining(_api_key, _model, papers, **_options):
                resumed_ids.extend(paper["id"] for paper in papers)
                return {
                    paper["id"]: {"relevant": True, "reason": "Relevant paper."}
                    for paper in papers
                }

            with patch(
                "filter_relevant_papers.call_messages_api",
                side_effect=complete_remaining,
            ):
                total, relevant = filter_papers(
                    input_path,
                    output_path,
                    api_key="test-key",
                    model="test-model",
                    batch_size=1,
                    max_tokens=256,
                    timeout=1,
                    retries=0,
                )

            self.assertEqual((total, relevant), (3, 3))
            self.assertEqual(resumed_ids, ["1", "2"])
            self.assertFalse(progress_path.exists())


if __name__ == "__main__":
    unittest.main()
