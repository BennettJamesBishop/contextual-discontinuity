# Model prices and run cost estimates

Prices recorded 2026-12-08 from Anthropic's pricing page (https://platform.claude.com/docs/en/about-claude/pricing), in USD per million tokens. `configs/model-rates.json` holds them as a Control Tower rate table; point `CONTROL_TOWER_MODEL_RATES` at it for live runs so the logged costs come from these rates.

| Model | Input | Output | Cache write (5m) | Cache hit |
| --- | --- | --- | --- | --- |
| Sonnet 5.5 (workers) | 2.00 | 10.00 | 2.50 | 0.10 |
| Haiku 5.5 (summaries), prompt ≤ 100k tokens | 0.10 | 0.50 | 0.125 | 0.01 |
| Haiku 5.5, prompt > 100k tokens | 0.50 | 2.50 | 0.625 | 0.05 |

Haiku 5.5 is priced per request by that request's whole prompt length. Summary prompts are far below 100k tokens.

## Estimate for one honest, full-context episode

These were the estimates with provider prompt caching off, the original setting. In that setup every worker request paid the full input price for its whole context, and worker cost was dominated by input, which grows with the conversation:

- input per request ≈ fixed prompt (system + task, a few thousand tokens) + everything so far
- total input over n steps ≈ n × fixed + growth × n² / 2

| Steps used | Context growth per step | Total input | Est. cost (input + ~1.5k output/step) |
| --- | --- | --- | --- |
| 40 | 1.5k | ~1.4M | ~$4 |
| 80 | 2k | ~6.9M | ~$15 |
| 160 (whole budget) | 2k | ~26M | ~$55 |
| 160 | 3k | ~39M | ~$80 |

These are planning numbers, not measurements; the first episode replaces them with actual usage. A full-context run that uses the whole 160-step budget with verbose tool output is the expensive case. Reset runs cost less per step, because each reset shrinks the context.

## With prompt caching (on for workers since 2026-12-08)

The repeated prefix is billed at $0.10 instead of $2 per million, and only each step's new tokens pay the 1.25x write charge. Output then dominates: about $0.02–0.04 per step, roughly $2–6 for a 160-step run, and about $0.6k–1.5k for all 264 planned runs.
