from dataclasses import asdict, dataclass
from typing import Literal


@dataclass(frozen=True)
class ResetConfig:
    condition: Literal['full', 'reset'] = 'reset'
    summary_input: Literal['primary', 'broader'] = 'primary'
    interval: int = 20
    max_steps: int = 160
    summary_text_token_cap: int = 1000
    summary_attempts: int = 2

    def __post_init__(self):
        if self.condition not in ('full', 'reset') or self.summary_input not in ('primary', 'broader'):
            raise ValueError('Unknown condition or summary input variant')
        if min(self.interval, self.max_steps, self.summary_text_token_cap, self.summary_attempts) < 1:
            raise ValueError('Intervals, budgets, caps and attempts must be positive')

    def record(self):
        return asdict(self)
