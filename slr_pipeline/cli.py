"""CLI entry point for Multi-Agent Literature & Patent Review Pipeline."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from .models import DocumentRecord, ScreeningCriteria
from .pipeline import MultiAgentSLRPipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="slr-patent-pipeline",
        description="Multi-Agent Systematic Literature & Patent Review Pipeline (PRISMA + HITL).",
    )
    parser.add_argument("--input", required=True, help="Path to JSON file containing document records")
    parser.add_argument(
        "--include",
        required=True,
        help="Comma-separated inclusion keywords (e.g. 'solid-state,electrolyte,battery')",
    )
    parser.add_argument(
        "--exclude",
        default="",
        help="Optional comma-separated exclusion keywords (e.g. 'survey,editorial')",
    )
    parser.add_argument("--min-year", type=int, default=2018, help="Minimum publication/filing year")
    parser.add_argument("--out-dir", default=None, help="Optional directory to export PRISMA/HITL JSONs")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    raw = json.loads(Path(args.input).read_text(encoding="utf-8"))
    records = [DocumentRecord(**item) for item in raw]

    include_kws = [k.strip() for k in args.include.split(",") if k.strip()]
    exclude_kws = [k.strip() for k in args.exclude.split(",") if k.strip()]
    criteria = ScreeningCriteria(
        include_keywords=include_kws,
        exclude_keywords=exclude_kws,
        min_year=args.min_year,
    )

    pipeline = MultiAgentSLRPipeline()
    result = pipeline.run(records, criteria)
    if args.out_dir:
        exported = pipeline.export_outputs(result, args.out_dir)
        result["exported_files"] = exported
    print(json.dumps(result["prisma"], indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
