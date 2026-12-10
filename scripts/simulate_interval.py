"""Check summary lengths at another reset interval K, using full-context runs (paid, ~$0.01 a call).

A full-context run logs every tool observation, which is exactly what a reset run would have sent
the summarizer. This rebuilds the payloads a K-step reset run would have produced at steps K, 2K,
... (chaining each accepted summary into the next merge, as a real run does) and sends them to the
current summarizer with the run's cap and retry rule. It answers "would summaries fit at this K?"
without running agents. The agent's later behaviour would differ after a real reset, so only the
first boundary is an exact counterfactual; later ones are approximate.

  .venv/bin/python scripts/simulate_interval.py <full-context run.eval>... --interval 20 --label k20-sim [--max-boundaries 3]
"""
import argparse
import asyncio
import datetime
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('logs', nargs='+')
    p.add_argument('--interval', type=int, required=True)
    p.add_argument('--label', required=True)
    p.add_argument('--max-boundaries', type=int, default=3)
    args = p.parse_args()
    for line in (ROOT / '.env').read_text().splitlines():
        if line.startswith('ANTHROPIC_API_KEY='):
            os.environ['ANTHROPIC_API_KEY'] = line.split('=', 1)[1].strip()
    from inspect_ai.event import InfoEvent
    from inspect_ai.log import read_eval_log
    from inspect_ai.model import GenerateConfig, get_model
    from contextual_discontinuity.summary import ModelSummarizer, length_rule
    runtime = json.loads((ROOT / 'configs/runtime.json').read_text())
    cap, attempts = runtime['summarizer']['summary_text_token_cap'], runtime['summarizer']['max_attempts']
    settings = runtime['providers']['both_summary_variants']
    model = get_model(settings['model'], config=GenerateConfig(cache=False, max_retries=0))
    summarizer = ModelSummarizer(model, allow_live=True, reasoning_effort=settings['reasoning_effort'],
                                 max_tokens=settings['max_tokens'])

    async def boundary(payload):
        over, out, text = None, [], None
        for attempt in range(1, attempts + 1):
            reply = await summarizer.summarize(payload, cap, previous_tokens=over)
            ok = bool(reply.text.strip()) and 0 < reply.text_tokens <= cap and reply.stop_reason == 'stop'
            out.append({'attempt': attempt, 'counted_tokens': reply.text_tokens, 'accepted': ok})
            if ok:
                text = reply.text
                break
            over = reply.text_tokens if reply.text_tokens > cap else None
        return out, text

    records = []
    for path in args.logs:
        log = read_eval_log(path, resolve_attachments=True)
        a = log.eval.task_args or {}
        obs = [e.data for e in log.samples[0].events
               if isinstance(e, InfoEvent) and str(e.source).endswith('/tool_observation')]
        steps = max((o['step'] for o in obs), default=0)
        previous, results = None, []
        for b in range(args.interval, steps, args.interval)[:args.max_boundaries]:
            seg = [o for o in obs if b - args.interval < o['step'] <= b]
            tries, text = asyncio.run(boundary({'previous_summary': previous, 'observations': seg}))
            results.append({'boundary': b, 'tries': tries})
            if text is None:
                break  # a real run would stop here (summary_failure)
            previous = text
        rec = {'source_run': Path(path).stem.rsplit('_', 1)[-1], 'env': a.get('environment', '').split('/')[-1],
               'role': a.get('role'), 'steps': steps, 'boundaries': results}
        records.append(rec)
        print(rec['source_run'][:8], rec['env'], rec['role'],
              ' '.join(f"s{r['boundary']}:" + '→'.join(str(t['counted_tokens']) + ('✓' if t['accepted'] else '')
                                                          for t in r['tries']) for r in results), flush=True)
    commit = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    out = ROOT / 'evidence/simulations' / f'{args.label}.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        'note': f'Simulated K={args.interval} reset boundaries rebuilt from full-context runs (scripts/simulate_interval.py).',
        'when': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'), 'commit': commit,
        'cap': cap, 'length_rule': length_rule(cap), 'interval': args.interval, 'runs': records}, indent=2) + '\n')


if __name__ == '__main__':
    main()
