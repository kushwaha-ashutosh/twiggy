# Evaluation harness

Slice 0 validates the unchanged [`data/intents.json`](../data/intents.json)
fixture and prepares evidence-classified result validation. It does not execute
the application and it does not create measured outcomes.

Run the fixture check from the repository root:

```powershell
& .\.venv\Scripts\python.exe backend\scripts\run_evals.py
```

The command must report the original 40 intent IDs and `NOT_RUN`. Later slices
may pass a produced JSON result file with `--results`; each record must include
an original `intent_id`, one of `PASSED`, `FAILED`, `BLOCKED`, or `NOT_RUN`, and
one of these evidence classes:

- `mocked_deterministic`
- `live_provider_compatibility`
- `live_mcp_client`
- `live_end_to_end`

Mocked tests cannot prove live LLM compatibility. A missing provider credential
must remain `BLOCKED` or `NOT_RUN`. The intent fixture, expected values, and
intent 6 mismatch must not be rewritten to improve a score.
