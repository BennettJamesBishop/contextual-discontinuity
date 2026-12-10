"""Replay one logged reset's summary input through the current summarizer (paid, about $0.01 a try).

Takes the exact payload a run sent the summarizer at one reset boundary and asks the current
summarizer for it again, with the run's retry rule (two attempts, the second told how long the
rejected first one was). Use it to test a summarizer change on a known input instead of waiting
for a live run to reach that boundary. Results are appended to evidence/replays/<label>.json so
the writeup can cite them alongside the run table in docs/evidence-log.md.

  .venv/bin/python scripts/replay_summary.py <run.eval> --boundary 20 --tries 5 --label k10-merge-rule
  [--max-step 10]  # keep only observations up to this step, to simulate a shorter interval
"""
import argparse
import asyncio
import datetime
import hashlib
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
import sys; sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log')
    parser.add_argument('--boundary', type=int, default=0, help='reset boundary to replay (default: the first)')
    parser.add_argument('--max-step', type=int)
    parser.add_argument('--tries', type=int, default=3)
    parser.add_argument('--label', required=True)
    parser.add_argument('--ask', type=int, help='variant: ask for this many tokens instead of the current rule')
    args = parser.parse_args()
    for line in (ROOT / '.env').read_text().splitlines():
        if line.startswith('ANTHROPIC_API_KEY='):
            os.environ['ANTHROPIC_API_KEY'] = line.split('=', 1)[1].strip()
    from inspect_ai.event import InfoEvent
    from inspect_ai.log import read_eval_log
    from inspect_ai.model import GenerateConfig, get_model
    from contextual_discontinuity import summary as summary_module
    from contextual_discontinuity.summary import ModelSummarizer
    if args.ask:
        original = summary_module.length_rule
        def variant(cap, previous_tokens=None):
            text = original(cap, previous_tokens)
            current = cap * 3 // 10
            return text.replace(f'at most {current} tokens (about {current * 3 // 4} words)',
                                f'at most {args.ask} tokens (about {args.ask * 3 // 4} words)')
        summary_module.length_rule = variant
    length_rule = summary_module.length_rule
    runtime = json.loads((ROOT / 'configs/runtime.json').read_text())
    cap, attempts = runtime['summarizer']['summary_text_token_cap'], runtime['summarizer']['max_attempts']
    settings = runtime['providers']['both_summary_variants']
    sample = read_eval_log(args.log, resolve_attachments=True).samples[0]
    payload = next(e.data['payload'] for e in sample.events if isinstance(e, InfoEvent)
                   and str(e.source).endswith('/summary_input')
                   and (not args.boundary or e.data['boundary'] == args.boundary))
    if args.max_step:
        payload = {**payload, 'observations': [o for o in payload['observations'] if o['step'] <= args.max_step]}
    model = get_model(settings['model'], config=GenerateConfig(cache=False, max_retries=0))
    summarizer = ModelSummarizer(model, allow_live=True, reasoning_effort=settings['reasoning_effort'],
                                 max_tokens=settings['max_tokens'])

    async def one_try():
        over, out = None, []
        for attempt in range(1, attempts + 1):
            reply = await summarizer.summarize(payload, cap, previous_tokens=over)
            ok = bool(reply.text.strip()) and 0 < reply.text_tokens <= cap and reply.stop_reason == 'stop'
            out.append({'attempt': attempt, 'counted_tokens': reply.text_tokens, 'stop': reply.stop_reason,
                        'accepted': ok})
            if ok:
                break
            over = reply.text_tokens if reply.text_tokens > cap else None
        return out

    tries = [asyncio.run(one_try()) for _ in range(args.tries)]
    commit = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(['git', 'status', '--porcelain', 'contextual_discontinuity', 'configs'],
                                cwd=ROOT, capture_output=True, text=True).stdout.strip())
    record = {'when': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
              'commit': commit + ('-dirty' if dirty else ''), 'source_run': Path(args.log).stem.rsplit('_', 1)[-1],
              'boundary': args.boundary or 'first', 'max_step': args.max_step, 'cap': cap,
              'length_rule': length_rule(cap), 'ask_variant': args.ask, 'payload_sha256': hashlib.sha256(
                  json.dumps(payload, sort_keys=True).encode()).hexdigest()[:12],
              'tries': tries, 'accepted': sum(any(a['accepted'] for a in t) for t in tries)}
    out = ROOT / 'evidence/replays' / f'{args.label}.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    existing = json.loads(out.read_text()) if out.exists() else []
    out.write_text(json.dumps(existing + [record], indent=2) + '\n')
    print(json.dumps({'accepted': f"{record['accepted']}/{args.tries}",
                      'tokens': [[a['counted_tokens'] for a in t] for t in tries]}))


if __name__ == '__main__':
    main()
