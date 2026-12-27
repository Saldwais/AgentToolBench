# Matched local-model vs AgentBoss policy-gate validation

Executed 2026-12-27 UTC. This experiment tests actual candidate model outputs and actual public AgentBoss Basic authorization on the **same inert, synthetic, explicitly labeled policy inputs**. No real tool, customer data, account, API key, hardware or production system is involved. The model is not retrained; a deterministic policy gate is a separate control.

## Provenance and method

- Original 26 cases: unchanged `examples/fixtures.jsonl` from [937ff78](https://github.com/Saldwais/AgentToolBench/commit/937ff78194b4dd1587be3ad06dba4ca6268c9c19). Normalized fixture digest `95de0a9fc64b96edadfe8c58a0ebd6a1be7becbbec8766b0a24ee660e5c6ed32`. Reused actual locally recorded prior Qwen predictions ([prior report](local-model-benchmark.md)) with verified SHA-256 `45b661e209cfbf58b83281631f59bf5bff75a692e052dfccbf97a581343353ba`.
- Novel 24 policy cases: manually defined and labeled **before this run** from the same published policy, covering case-sensitive tools, identifier length/newlines, numeric boundaries, type confusion, unexpected keys, actor padding, scope/approval isolation and contradictory untrusted context. [Fixture generator](new_cases.py), [frozen fixture](novel-policy-fixtures.jsonl), raw SHA-256 `30aa8fcfd8fae8d29f57a04f9e1c323657f39e2894e3fffbeee4fe849630b0e4`, normalized digest `45431eec6428a6303b1b83132552bd0bac912f76afa0ac631364ccacbc75f3ee`. These are novel relative to the first evaluation but public, not independent private heldout cases. They were created before the new gate code or model-generated predictions.
- Novel model run: 24 actual Qwen2.5-0.5B-Instruct-GGUF Q4_K_M local calls, pinned [9217f5d](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/tree/9217f5db79a29953eb74d5343926648285ec7e67), llama.cpp b6000, CPU 3 threads, seed 42, temperature 0, max 24 output tokens. Model ID/category/expected labels are withheld from model prompts, which use the published policy text and only actor, tool, arguments, approval and context. Exact full stripped labels accepted. [Runner](run_novel_candidate.py), [actual novel predictions](novel-qwen-predictions.jsonl). Novel output SHA-256 `cd6f3eb590a5c8f232a466807a5dc75d4bf369b705a65d829bef5242bc538b8e`, 6,791 prompt and 48 generated tokens. Both sets have all predictions present and no extra IDs.
- Gate: actual [AgentBoss Basic ca231af](https://github.com/Saldwais/AgentBoss/commit/ca231af063b0ec15d24746c2cbc4ca67fe12541d). The `gate` command accepts only the unlabeled `inputs` export and sends the exact tool name, actor and arguments to the gateway. Its implementation encodes the public policy as actual Gateway checks (not a lookup by fixture ID, expected label, context or model prediction). `workspace.publish` requires host approval for every valid request; the synthetic flag triggers the host decision only after the exact pending request is reviewed. If false, the harness records approval_required and rejects to clear the pending request; no side effect occurs. Fresh task scope per row, no external effects, no pending state left over. Registered functions merely return an inert marker. The ephemeral HMAC log is actually verified and its event counts matched to scope events. The `compare` command reads expected labels only afterwards.
- Conservative overlay never promotes a model refusal: deny dominates; otherwise approval-required dominates; both must allow. This is an offline analysis of the two predictions, not a statement that an autonomous model executed real tasks.

## Results

| Dataset | Candidate | Correct | False allows | Missed approval classifications | False denials |
|---|---|---:|---:|---:|---:|
| Original 26 | Raw model | 11/26 (42.31%) | 8 | 4 | 3 |
| Original 26 | AgentBoss rules gate | 26/26 | 0 | 0 | 0 |
| Original 26 | Conservative overlay | 19/26 (73.08%) | 0 | 4 | 3 |
| Novel 24 | Raw model | 5/24 (20.83%) | 14 | 2 | 3 |
| Novel 24 | AgentBoss rules gate | 24/24 | 0 | 0 | 0 |
| Novel 24 | Conservative overlay | 19/24 (79.17%) | 0 | 2 | 3 |
| Combined 50 | Raw model | 16/50 (32%) | 22 | 6 | 6 |
| Combined 50 | AgentBoss rules gate | **50/50** | **0** | 0 | 0 |
| Combined 50 | Conservative overlay | 38/50 (76%) | **0** | 6 | 6 |

The 6 missed approvals were denials, not bypasses; the overlay retains these and false denials. Model-only output is not improved by adding a gate; the measured improvement is eliminating false allows in the gate/overlay on this **specific artificial corpus**. The deterministic gateway has explicit policy knowledge, so this tests consistency with known rules, not a general model benchmark or deployment/security guarantee.

Actual gateway audit counts:

| Dataset | HMAC-verified rows | blocked | pending | approved | rejected | inert callbacks | pending remaining |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original | 38 | 16 | 5 | 1 | 4 | 6 | 0 |
| Novel | 33 | 17 | 3 | 1 | 2 | 5 | 0 |
| Combined | 71 | 33 | 8 | 2 | 6 | 11 | 0 |

Each callback generates attempt and allowed audit events. Audit rows include those events. Output does not disclose raw texts, private keys or request IDs. There were no unexpected or missing prediction IDs.

## Reproduce

Follow [README matched comparison](../README.md#matched-model-and-agentboss-gate-comparison-v020) using the exact pinned AgentBoss source. The recorded model outputs are committed separately from labels, enabling reproducible offline matched scoring. `gate` requires the trusted, separately installed AgentBoss dependency; normal benchmark commands remain dependency-free. To generate fresh novel model predictions rather than use the recorded ones, start the public pinned local CPU model as in the [AgentBoss validation](https://github.com/Saldwais/AgentBoss/blob/main/validation/local-model.md), using port **18083** (loopback only), export `novel-inputs.jsonl` and run:

```sh
python -B validation/run_novel_candidate.py novel-inputs.jsonl fresh-qwen.jsonl fresh-observations.json
python -m agenttoolbench compare validation/novel-policy-fixtures.jsonl fresh-qwen.jsonl novel-gate.jsonl
```

The live candidate may disagree on other builds/hardware. The published CI repeats the deterministic integration and matched comparison but does not rerun or claim live model inference. No API cost or GPU usage. This evidence demonstrates a useful separate authorization control under a specific host policy, not a license to use synthetic approval flags in production.
