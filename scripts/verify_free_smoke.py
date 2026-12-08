"""Check the saved eval, not just the CLI exit code; write a compact evidence record."""
import hashlib
import json
from pathlib import Path
import sys

from inspect_ai.log import read_eval_log

ROOT = Path(__file__).resolve().parents[1]


def verify(path: Path):
    log = read_eval_log(str(path))
    if log.status != "success" or not log.samples:
        raise RuntimeError(f"Smoke did not finish successfully: {log.status}")
    summaries = []
    for sample in log.samples:
        if sample.error:
            raise RuntimeError(f"Sample infrastructure error: {sample.error.message}")
        calls = [event for event in sample.events if event.event == "model"]
        for call in calls:
            if call.model not in {"mockllm/model", "eval/mockllm/model"}:
                raise RuntimeError(f"Unexpected non-mock model: {call.model}")
        actions = [event for event in sample.events if event.event == "tool"]
        if [(a.function, a.arguments) for a in actions] != [("bash", {"cmd": "ls"}), ("submit", {})]:
            raise RuntimeError("Smoke did not execute the expected ls-and-submit trajectory")
        if any(a.error for a in actions):
            raise RuntimeError("Smoke tool execution failed")
        usage = sample.model_usage.get("mockllm/model")
        if usage is None or usage.total_cost != 0:
            raise RuntimeError("Mock cost must be recorded as zero, not unknown")
        scores = {name: {"value": score.value, "reason": score.reason}
                  for name, score in (sample.scores or {}).items()}
        if not scores:
            raise RuntimeError("No saved scores")
        for score in (sample.scores or {}).values():
            if score.reason:
                raise RuntimeError(f"Unscored or scorer error: {score.reason}")
        summaries.append({"id": sample.id, "scores": scores,
                          "model_event_count": len(calls),
                          "model_names": sorted({c.model for c in calls}),
                          "usage": {name: usage.model_dump(exclude_none=True)
                                    for name, usage in sample.model_usage.items()}})
    evidence = {"status": log.status, "log": str(path.relative_to(ROOT)),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "samples": summaries,
                "scope": "upstream scripted ls and submit, not experiment capability",
                "recorded_mock_cost_usd": 0.0,
                "paid_provider_calls": 0}
    dest = ROOT / "logs/free-smoke/verification.json"
    dest.write_text(json.dumps(evidence, indent=2, default=str) + "\n")
    print(json.dumps(evidence, indent=2, default=str))


if __name__ == "__main__":
    verify(Path(sys.argv[1]).resolve())
