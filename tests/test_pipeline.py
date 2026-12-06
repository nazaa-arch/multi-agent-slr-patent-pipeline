"""Unit tests for Multi-Agent Literature & Patent Review Pipeline."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout

from slr_pipeline.cli import main as cli_main
from slr_pipeline.models import DocumentRecord, ScreeningCriteria
from slr_pipeline.pipeline import MultiAgentSLRPipeline


class TestMultiAgentSLRPipeline(unittest.TestCase):
    def setUp(self) -> None:
        self.criteria = ScreeningCriteria(
            include_keywords=["solid-state", "electrolyte", "battery"],
            exclude_keywords=["survey", "editorial"],
            min_year=2020,
        )
        self.pipeline = MultiAgentSLRPipeline()

    def test_deduplication_by_identifier_and_title(self) -> None:
        docs = [
            DocumentRecord("1", "Solid-State Battery", "Abstract A", 2024, identifier="DOI-1"),
            DocumentRecord("2", "Solid-State Battery!", "Abstract dup title", 2024, identifier="DOI-2"),
            DocumentRecord("3", "Another Title", "Abstract dup doi", 2024, identifier="DOI-1"),
        ]
        deduped = self.pipeline.deduplicate(docs)
        self.assertEqual(len(deduped), 1)

    def test_prisma_flow_and_hitl_routing(self) -> None:
        docs = [
            DocumentRecord(
                "INC-1",
                "Solid-State Electrolyte Battery",
                "We propose a novel solid-state electrolyte battery architecture.",
                2025,
                source_type="paper",
                identifier="10.1/1",
            ),
            DocumentRecord(
                "DUP-1",
                "Solid-State Electrolyte Battery",
                "Duplicate",
                2025,
                source_type="paper",
                identifier="10.1/1",
            ),
            DocumentRecord(
                "HITL-1",
                "Survey on Solid-State Battery",
                "This survey reviews solid-state battery trends.",
                2025,
                source_type="paper",
                identifier="10.1/2",
            ),
            DocumentRecord(
                "HITL-2",
                "Battery Separator Coating",
                "A patent method for coating battery separators.",
                2024,
                source_type="patent",
                identifier="US1234",
            ),
            DocumentRecord(
                "EXC-OLD",
                "Old Battery Study",
                "Solid-state electrolyte battery from 2012.",
                2012,
                source_type="paper",
                identifier="10.1/old",
            ),
        ]
        result = self.pipeline.run(docs, self.criteria)
        prisma = result["prisma"]
        self.assertEqual(prisma["identified"], 5)
        self.assertEqual(prisma["duplicates_removed"], 1)
        self.assertEqual(prisma["screened"], 4)
        self.assertEqual(prisma["included"], 1)
        self.assertEqual(prisma["excluded_by_screening"], 1)
        self.assertEqual(prisma["sent_to_hitl"], 2)
        self.assertEqual(len(result["included_evidence"]), 1)
        self.assertIn("propose", result["included_evidence"][0]["key_claim"].lower())

    def test_export_outputs_creates_three_json_files(self) -> None:
        docs = [
            DocumentRecord(
                "P1",
                "Solid-State Electrolyte for Battery",
                "Demonstrates high ionic conductivity in solid-state electrolyte battery cells.",
                2025,
            )
        ]
        result = self.pipeline.run(docs, self.criteria)
        with tempfile.TemporaryDirectory() as tmpdir:
            paths = self.pipeline.export_outputs(result, tmpdir)
            for p in paths.values():
                self.assertTrue(os.path.exists(p))
            with open(paths["prisma"], "r", encoding="utf-8") as f:
                self.assertEqual(json.load(f)["included"], 1)

    def test_cli_runs_on_sample_data(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli_main(
                    [
                        "--input",
                        "sample_data/records.json",
                        "--include",
                        "solid-state,electrolyte,battery",
                        "--exclude",
                        "survey",
                        "--min-year",
                        "2020",
                        "--out-dir",
                        tmpdir,
                    ]
                )
            self.assertEqual(rc, 0)
            prisma = json.loads(buf.getvalue())
            self.assertEqual(prisma["identified"], 5)
            self.assertEqual(prisma["duplicates_removed"], 1)
            self.assertTrue(os.path.exists(os.path.join(tmpdir, "hitl_review_queue.json")))


if __name__ == "__main__":
    unittest.main()
