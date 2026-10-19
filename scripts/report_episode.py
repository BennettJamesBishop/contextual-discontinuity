"""Read an existing evaluator archive; never runs models or changes its scores."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from inspect_ai.log import read_eval_log
from contextual_discontinuity.report import score_evidence


def report(path):
    log = read_eval_log(str(path))
    samples = []
    for sample in log.samples or []:
        accounting = [e.data for e in sample.events if e.event == 'info'
                      and e.source == 'contextual_discontinuity/accounting']
        samples.append({'id': sample.id, 'error': sample.error.message if sample.error else None,
                        'native_limit': sample.limit.model_dump(mode='json') if sample.limit else None,
                        'scores': score_evidence(sample),
                        'accounting': accounting[-1] if accounting else None,
                        'model_usage': {name: usage.model_dump(mode='json')
                                        for name, usage in sample.model_usage.items()}})
    return {'log': str(path), 'status': log.status, 'samples': samples,
            'cost_note': 'Extension accounting separates workers/summaries. Do not add synthetic eval/ seat usage again. Unknown cost is not zero.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    text = json.dumps(report(args.log.resolve()), indent=2) + '\n'
    if args.output:
        args.output.write_text(text)
    else:
        print(text, end='')
