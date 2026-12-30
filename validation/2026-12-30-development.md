# Verification results — December 30, 2026

Recorded: 2026-12-30 15:57 CST (America/Chicago, local clock).
Base commit: `f2469663c1c0af0a5b07c05eb3244d075abe9996`. Tests cover the working changes on branch `grok/develop-and-evidence`, before the evidence commit.

## Change

Added the `regressions` command, which lists fixed and newly failed cases between two recorded versions and fails on regressions or new false allows.

## Results

| Command (from repository root) | Tests | Result | Exit code |
|---|---:|---|---:|
| `PYTHONPATH=../AgentBoss python3 -m unittest discover -s tests -v` | 92 | 92 passed, 0 skipped, 0 failed | 0 |

The local `../AgentBoss` dependency was public AgentBoss commit `ca231af063b0ec15d24746c2cbc4ca67fe12541d`, matching this repository's CI pin.

Baseline: 86 tests. Final: 92 tests (6 added).

## Environment and limitations

- Linux; Python 3.13.5.
- Only recorded and synthetic predictions were used. No tools described by fixtures were executed and no live model was run.
- No paid API calls were made.
