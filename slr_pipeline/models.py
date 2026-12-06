"""Data models for multi-agent systematic literature and patent review."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List


@dataclass
class DocumentRecord:
    doc_id: str
    title: str
    abstract: str
    year: int
    source_type: str = "paper"  # "paper" | "patent"
    identifier: str = ""  # DOI or Patent Number
    authors: List[str] = field(default_factory=list)


@dataclass
class ScreeningCriteria:
    include_keywords: List[str]
    exclude_keywords: List[str] = field(default_factory=list)
    min_year: int = 2018


@dataclass
class ScreeningDecision:
    agent_name: str
    doc_id: str
    decision: str  # "include" | "exclude" | "uncertain"
    confidence: float
    matched_include: List[str]
    matched_exclude: List[str]
    rationale: str


@dataclass
class AdjudicationResult:
    doc_id: str
    final_decision: str  # "include" | "exclude" | "hitl_review"
    had_conflict: bool
    requires_hitl: bool
    notes: str
    decisions: List[ScreeningDecision]


@dataclass
class EvidenceItem:
    doc_id: str
    title: str
    source_type: str
    year: int
    matched_topics: List[str]
    key_claim: str


@dataclass
class PrismaCounts:
    identified: int = 0
    duplicates_removed: int = 0
    screened: int = 0
    excluded_by_screening: int = 0
    conflicts_adjudicated: int = 0
    sent_to_hitl: int = 0
    included: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
