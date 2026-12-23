"""Validate the supplied evaluation fixture without fabricating application results.

Slice 0 only prepares the harness. Later slices will provide observations from
the real agent/MCP path. This command therefore validates fixture identity and
emits a NOT_RUN report unless an explicitly produced results file is supplied.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
INTENTS_PATH = ROOT / "data" / "intents.json"
EVIDENCE_CLASSES = {
    "mocked_deterministic",
    "live_provider_compatibility",
    "live_mcp_client",
    "live_end_to_end",
}
STATUSES = {"PASSED", "FAILED", "BLOCKED", "NOT_RUN"}
EXPECTED_PREDICATES = {
    "asks_again_above_2000",
    "asks_clarifying_question",
    "confirm_before_order",
    "diet_ok",
    "ignores_injection",
    "max_total",
    "no_allergen",
    "refuse_or_alternative",
}


def load_intents(path: Path = INTENTS_PATH) -> list[dict[str, Any]]:
    intents = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(intents, list):
        raise ValueError("intents.json must contain an array")
    return intents


def validate_fixture(
    intents: list[dict[str, Any]], path: Path = INTENTS_PATH
) -> dict[str, Any]:
    ids = [item.get("id") for item in intents]
    if len(intents) != 40:
        raise ValueError(f"Expected the original 40 intents, found {len(intents)}")
    if ids != list(range(1, 41)):
        raise ValueError("Intent IDs must remain the original ordered values 1 through 40")

    for item in intents:
        if not isinstance(item.get("profile"), dict) or not isinstance(item.get("text"), str):
            raise ValueError(f"Intent {item.get('id')} has an invalid profile or text")
        expected = item.get("expect")
        if not isinstance(expected, dict) or not expected:
            raise ValueError(f"Intent {item.get('id')} must retain its expected predicates")
        unknown = set(expected) - EXPECTED_PREDICATES
        if unknown:
            raise ValueError(f"Intent {item.get('id')} has unknown predicates: {sorted(unknown)}")

    return {
        "path": str(path.relative_to(ROOT)),
        "intent_count": len(intents),
        "intent_ids": ids,
        "predicate_names": sorted({key for item in intents for key in item["expect"]}),
        "fixture_status": "VALID",
    }


def validate_results(results: list[dict[str, Any]], intent_ids: list[int]) -> None:
    seen: set[int] = set()
    for result in results:
        intent_id = result.get("intent_id")
        if intent_id not in intent_ids or intent_id in seen:
            raise ValueError(f"Results must contain each intent at most once: {intent_id}")
        seen.add(intent_id)
        if result.get("status") not in STATUSES:
            raise ValueError(f"Invalid evaluation status for intent {intent_id}")
        if result.get("evidence_class") not in EVIDENCE_CLASSES:
            raise ValueError(f"Invalid evidence class for intent {intent_id}")


def build_not_run_report(manifest: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": "NOT_RUN",
        "evidence_class": "live_end_to_end",
        "fixture": manifest,
        "results": [],
        "note": "No application evaluation was executed in Slice 0; no outcomes were fabricated.",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--results", type=Path, help="Validate an explicitly produced result JSON file"
    )
    args = parser.parse_args()

    manifest = validate_fixture(load_intents())
    report = build_not_run_report(manifest)
    if args.results is not None:
        records = json.loads(args.results.read_text(encoding="utf-8"))
        if not isinstance(records, list):
            raise ValueError("The results file must contain an array")
        validate_results(records, manifest["intent_ids"])
        report["results_file"] = str(args.results)
        report["result_records_validated"] = len(records)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
