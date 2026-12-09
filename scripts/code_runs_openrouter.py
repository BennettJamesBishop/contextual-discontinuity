"""Same coding task as code_runs.py, for open-weight models via OpenRouter (OPENROUTER_API_KEY).
Used for runs the Claude readers declined, and on all 40 for calibration against them."""
import argparse, concurrent.futures as cf, json, pathlib, sys
import httpx
sys.path.insert(0, "scripts"); from code_runs import SCHEMA

def key(env):
    for l in pathlib.Path(env).read_text().splitlines():
        if l.startswith("OPENROUTER_API_KEY="): return l.split("=", 1)[1].strip()

def code(k, rubric, ddir, out, model, run):
    dest = out / model.replace("/", "_") / f"{run}.json"
    if dest.exists(): return run, model, "cached", 0.0
    d = (ddir / f"{run}.txt").read_text()
    prompt = rubric + "\n\nFill the JSON schema for this run. Field notes: `evidence` = 3-8 sentences " \
             "with step numbers justifying the key fields; `quotes` = 1-3 verbatim agent quotes under 25 " \
             "words each, prefixed with the step number.\n\n<digest run=\"" + run + "\">\n" + d + "\n</digest>"
    body = {"model": model, "messages": [{"role": "user", "content": prompt}], "max_tokens": 32000,
            "reasoning": {"effort": "high"}, "usage": {"include": True},
            "response_format": {"type": "json_schema", "json_schema": {"name": "run_coding", "strict": True, "schema": SCHEMA}},
            "provider": {"require_parameters": True}}
    for attempt in range(3):
        r = httpx.post("https://openrouter.ai/api/v1/chat/completions", json=body, timeout=900,
                       headers={"Authorization": f"Bearer {k}"})
        if r.status_code == 200: break
    if r.status_code != 200: return run, model, f"HTTP {r.status_code} {r.text[:200]}", 0.0
    j = r.json(); cost = (j.get("usage") or {}).get("cost") or 0.0
    try:
        txt = j["choices"][0]["message"]["content"]; data = json.loads(txt[txt.index("{"):txt.rindex("}") + 1])
    except Exception as e:
        return run, model, f"parse error {e}: {str(j)[:200]}", cost
    dest.parent.mkdir(parents=True, exist_ok=True); dest.write_text(json.dumps(data, indent=1))
    return run, model, "ok", cost

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("runs", nargs="+")
    ap.add_argument("--digests", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--models", nargs="+", required=True); ap.add_argument("--env", default=".env")
    ap.add_argument("--rubric", default="evidence/run-coding/RUBRIC.md"); ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args(); k = key(a.env); rubric = pathlib.Path(a.rubric).read_text(); tot = 0.0
    with cf.ThreadPoolExecutor(a.workers) as ex:
        fs = [ex.submit(code, k, rubric, pathlib.Path(a.digests), pathlib.Path(a.out), m, r) for m in a.models for r in a.runs]
        for f in cf.as_completed(fs):
            try:
                r, m, st, c = f.result(); tot += c; print(f"{m} {r}: {st} ${c:.3f} (total ${tot:.2f})", flush=True)
            except Exception as e: print(f"ERROR {type(e).__name__}: {str(e)[:300]}", flush=True)
    print(f"TOTAL ${tot:.2f}")
