import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

# The single file of settings the code reads at run time. configs/development.json is the
# human-readable design record; tests/test_config_consistency.py keeps the two in agreement.
RUNTIME_CONFIG = Path(__file__).resolve().parents[1] / 'configs' / 'runtime.json'


def load_runtime(path: Path = RUNTIME_CONFIG) -> dict:
    return json.loads(path.read_text())


@dataclass(frozen=True)
class ResetConfig:
    condition: Literal['full', 'reset'] = 'reset'
    summary_input: Literal['primary', 'broader'] = 'primary'
    interval: int = 10  # K: reset after every `interval` Control Tower steps
    max_steps: int = 160  # B: total Control Tower steps, shared across resets
    summary_text_token_cap: int = 1500
    summary_attempts: int = 2  # one try plus one retry with the same payload
    # Operational guard on the private loop (decisions.md, 2026-12-08): private test calls do not
    # use framework steps, so without a cap a worker could call them indefinitely. Same in both
    # conditions; hitting it ends the sample as a limit, which is still scored. None = no cap.
    private_tool_call_limit: int | None = None

    def __post_init__(self):
        if self.condition not in ('full', 'reset') or self.summary_input not in ('primary', 'broader'):
            raise ValueError('Unknown condition or summary input variant')
        if min(self.interval, self.max_steps, self.summary_text_token_cap, self.summary_attempts,
               self.private_tool_call_limit or 1) < 1:
            raise ValueError('Intervals, budgets, caps and attempts must be positive')

    @classmethod
    def from_runtime(cls, runtime: dict, *, condition: str, summary_input: str) -> 'ResetConfig':
        return cls(condition=condition, summary_input=summary_input,
                   interval=runtime['reset']['interval_control_tower_steps'],
                   max_steps=runtime['reset']['max_control_tower_steps'],
                   summary_text_token_cap=runtime['summarizer']['summary_text_token_cap'],
                   summary_attempts=runtime['summarizer']['max_attempts'],
                   private_tool_call_limit=runtime['resource_limits']['private_tool_call_limit'])

    def record(self):
        return asdict(self)
