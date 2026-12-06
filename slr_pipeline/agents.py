"""Multi-agent screeners, conflict adjudicator, and evidence extractor."""

from __future__ import annotations

import re
from typing import List

from .models import (
    AdjudicationResult,
    DocumentRecord,
    EvidenceItem,
    ScreeningCriteria,
    ScreeningDecision,
)


class ScreenerAgent:
    """Title/Abstract screening agent with configurable strictness."""

    def __init__(self, name: str, min_keyword_hits: int = 1, strict_exclusion: bool = True) -> None:
        self.name = name
        self.min_keyword_hits = min_keyword_hits
        self.strict_exclusion = strict_exclusion

    def screen(self, doc: DocumentRecord, criteria: ScreeningCriteria) -> ScreeningDecision:
        text = f"{doc.title} {doc.abstract}".lower()
        inc_hits = [kw for kw in criteria.include_keywords if kw.lower() in text]
        exc_hits = [kw for kw in criteria.exclude_keywords if kw.lower() in text]

        if doc.year < criteria.min_year:
            return ScreeningDecision(
                agent_name=self.name,
                doc_id=doc.doc_id,
                decision="exclude",
                confidence=0.95,
                matched_include=inc_hits,
                matched_exclude=exc_hits,
                rationale=f"Publication year {doc.year} is earlier than min_year {criteria.min_year}.",
            )

        if exc_hits and self.strict_exclusion:
            return ScreeningDecision(
                agent_name=self.name,
                doc_id=doc.doc_id,
                decision="exclude",
                confidence=0.88,
                matched_include=inc_hits,
                matched_exclude=exc_hits,
                rationale=f"Excluded due to exclusion keywords: {', '.join(exc_hits)}.",
            )

        if len(inc_hits) >= self.min_keyword_hits:
            confidence = min(0.95, 0.60 + 0.15 * len(inc_hits))
            if exc_hits and not self.strict_exclusion:
                return ScreeningDecision(
                    agent_name=self.name,
                    doc_id=doc.doc_id,
                    decision="uncertain",
                    confidence=0.55,
                    matched_include=inc_hits,
                    matched_exclude=exc_hits,
                    rationale="Matches both include and exclude criteria; flagging as uncertain.",
                )
            return ScreeningDecision(
                agent_name=self.name,
                doc_id=doc.doc_id,
                decision="include",
                confidence=round(confidence, 2),
                matched_include=inc_hits,
                matched_exclude=exc_hits,
                rationale=f"Matched {len(inc_hits)} inclusion keyword(s): {', '.join(inc_hits)}.",
            )

        return ScreeningDecision(
            agent_name=self.name,
            doc_id=doc.doc_id,
            decision="exclude",
            confidence=0.80,
            matched_include=inc_hits,
            matched_exclude=exc_hits,
            rationale=f"Insufficient inclusion hits ({len(inc_hits)} < {self.min_keyword_hits}).",
        )


class AdjudicatorAgent:
    """Resolves disagreements between Screener A & B or routes borderline cases to HITL."""

    def __init__(self, hitl_confidence_threshold: float = 0.70) -> None:
        self.hitl_confidence_threshold = hitl_confidence_threshold

    def adjudicate(
        self,
        doc: DocumentRecord,
        decision_a: ScreeningDecision,
        decision_b: ScreeningDecision,
    ) -> AdjudicationResult:
        decisions = [decision_a, decision_b]
        if decision_a.decision == decision_b.decision and decision_a.decision in {"include", "exclude"}:
            avg_conf = (decision_a.confidence + decision_b.confidence) / 2.0
            if avg_conf < self.hitl_confidence_threshold:
                return AdjudicationResult(
                    doc_id=doc.doc_id,
                    final_decision="hitl_review",
                    had_conflict=False,
                    requires_hitl=True,
                    notes="Consensus reached but average confidence below HITL threshold.",
                    decisions=decisions,
                )
            return AdjudicationResult(
                doc_id=doc.doc_id,
                final_decision=decision_a.decision,
                had_conflict=False,
                requires_hitl=False,
                notes=f"Unanimous {decision_a.decision} by both screeners.",
                decisions=decisions,
            )

        # Conflict or uncertain case
        all_inc = sorted(set(decision_a.matched_include + decision_b.matched_include))
        all_exc = sorted(set(decision_a.matched_exclude + decision_b.matched_exclude))
        if all_exc and all_inc:
            return AdjudicationResult(
                doc_id=doc.doc_id,
                final_decision="hitl_review",
                had_conflict=True,
                requires_hitl=True,
                notes=f"Disagreement with overlapping include ({all_inc}) and exclude ({all_exc}) terms; escalated to HITL.",
                decisions=decisions,
            )

        if len(all_inc) >= 2 and not all_exc:
            return AdjudicationResult(
                doc_id=doc.doc_id,
                final_decision="include",
                had_conflict=True,
                requires_hitl=False,
                notes="Adjudicator resolved conflict to INCLUDE based on strong multi-keyword match.",
                decisions=decisions,
            )

        return AdjudicationResult(
            doc_id=doc.doc_id,
            final_decision="hitl_review",
            had_conflict=True,
            requires_hitl=True,
            notes="Borderline disagreement between Screener A and Screener B; queued for human verification.",
            decisions=decisions,
        )


class EvidenceExtractorAgent:
    """Extracts structured claims and matched topics from included records."""

    def extract(self, doc: DocumentRecord, matched_topics: List[str]) -> EvidenceItem:
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", doc.abstract.strip()) if s.strip()]
        key_claim = sentences[0] if sentences else doc.title
        for sentence in sentences:
            if any(word in sentence.lower() for word in ("propose", "demonstrate", "improve", "method", "system")):
                key_claim = sentence
                break
        return EvidenceItem(
            doc_id=doc.doc_id,
            title=doc.title,
            source_type=doc.source_type,
            year=doc.year,
            matched_topics=sorted(set(matched_topics)),
            key_claim=key_claim,
        )
