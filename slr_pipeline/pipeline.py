"""End-to-end PRISMA systematic literature and patent review pipeline."""

from __future__ import annotations

import json
import re
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List, Sequence

from .agents import AdjudicatorAgent, EvidenceExtractorAgent, ScreenerAgent
from .models import (
    AdjudicationResult,
    DocumentRecord,
    EvidenceItem,
    PrismaCounts,
    ScreeningCriteria,
)


def _normalize_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", title.lower())


class MultiAgentSLRPipeline:
    """Coordinates deduplication, dual-agent screening, adjudication, HITL export, and evidence extraction."""

    def __init__(
        self,
        screener_a: ScreenerAgent | None = None,
        screener_b: ScreenerAgent | None = None,
        adjudicator: AdjudicatorAgent | None = None,
        extractor: EvidenceExtractorAgent | None = None,
    ) -> None:
        self.screener_a = screener_a or ScreenerAgent("Screener-A-Strict", min_keyword_hits=2, strict_exclusion=True)
        self.screener_b = screener_b or ScreenerAgent("Screener-B-Recall", min_keyword_hits=1, strict_exclusion=False)
        self.adjudicator = adjudicator or AdjudicatorAgent(hitl_confidence_threshold=0.70)
        self.extractor = extractor or EvidenceExtractorAgent()

    def deduplicate(self, records: Sequence[DocumentRecord]) -> List[DocumentRecord]:
        seen_ids = set()
        seen_titles = set()
        unique: List[DocumentRecord] = []
        for rec in records:
            ident = rec.identifier.strip().lower()
            norm_title = _normalize_title(rec.title)
            if (ident and ident in seen_ids) or (norm_title in seen_titles):
                continue
            if ident:
                seen_ids.add(ident)
            seen_titles.add(norm_title)
            unique.append(rec)
        return unique

    def run(
        self,
        records: Sequence[DocumentRecord],
        criteria: ScreeningCriteria,
    ) -> Dict[str, Any]:
        counts = PrismaCounts(identified=len(records))
        unique_records = self.deduplicate(records)
        counts.duplicates_removed = len(records) - len(unique_records)
        counts.screened = len(unique_records)

        adjudications: List[AdjudicationResult] = []
        included_evidence: List[EvidenceItem] = []
        hitl_queue: List[Dict[str, Any]] = []

        for doc in unique_records:
            dec_a = self.screener_a.screen(doc, criteria)
            dec_b = self.screener_b.screen(doc, criteria)
            adj = self.adjudicator.adjudicate(doc, dec_a, dec_b)
            adjudications.append(adj)

            if adj.had_conflict:
                counts.conflicts_adjudicated += 1

            if adj.final_decision == "include":
                counts.included += 1
                topics = dec_a.matched_include + dec_b.matched_include
                included_evidence.append(self.extractor.extract(doc, topics))
            elif adj.final_decision == "hitl_review":
                counts.sent_to_hitl += 1
                hitl_queue.append(
                    {
                        "doc_id": doc.doc_id,
                        "title": doc.title,
                        "source_type": doc.source_type,
                        "year": doc.year,
                        "notes": adj.notes,
                        "screener_decisions": [asdict(d) for d in adj.decisions],
                    }
                )
            else:
                counts.excluded_by_screening += 1

        return {
            "prisma": counts.to_dict(),
            "included_evidence": [asdict(item) for item in included_evidence],
            "hitl_queue": hitl_queue,
            "adjudications": [
                {
                    "doc_id": a.doc_id,
                    "final_decision": a.final_decision,
                    "had_conflict": a.had_conflict,
                    "requires_hitl": a.requires_hitl,
                    "notes": a.notes,
                }
                for a in adjudications
            ],
        }

    @staticmethod
    def export_outputs(result: Dict[str, Any], out_dir: str | Path) -> Dict[str, str]:
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        prisma_path = out / "prisma_summary.json"
        evidence_path = out / "included_evidence.json"
        hitl_path = out / "hitl_review_queue.json"

        prisma_path.write_text(json.dumps(result["prisma"], indent=2), encoding="utf-8")
        evidence_path.write_text(json.dumps(result["included_evidence"], indent=2), encoding="utf-8")
        hitl_path.write_text(json.dumps(result["hitl_queue"], indent=2), encoding="utf-8")

        return {
            "prisma": str(prisma_path),
            "evidence": str(evidence_path),
            "hitl_queue": str(hitl_path),
        }
