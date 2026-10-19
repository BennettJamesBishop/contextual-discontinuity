"""Materialize the recorded scorer patches locally; no containers or models run."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check_pins import check
from contextual_discontinuity.scorer_overlay import prepare

if __name__ == '__main__':
    check()
    print(prepare())
