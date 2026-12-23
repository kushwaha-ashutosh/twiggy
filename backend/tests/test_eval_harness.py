
from scripts.run_evals import build_not_run_report, load_intents, validate_fixture


def test_original_intents_fixture_is_validated_without_results() -> None:
    manifest = validate_fixture(load_intents())
    report = build_not_run_report(manifest)

    assert manifest["intent_count"] == 40
    assert manifest["intent_ids"] == list(range(1, 41))
    assert report["status"] == "NOT_RUN"
    assert report["results"] == []
