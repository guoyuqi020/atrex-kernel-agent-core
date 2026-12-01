---
name: evaluate
description: Measure candidate correctness and latency with full or subset Evaluate, or compare commits using ABBA.
---

# Evaluate

Read `.agents/skills/gpu-measurement/references/common.md` before the first GPU call.
Use this operation’s `--help` for current options and defaults; examples are not a complete schema.

```bash
python3 tools/sandbox.py --kind evaluate --no-sync
# Atrex-Bench only; diagnostic rather than full submission evidence:
python3 tools/sandbox.py --kind evaluate --mode correctness_only --no-sync
# ABBA comparison; baseline must be reachable in Agent Git:
python3 tools/sandbox.py --kind evaluate --baseline-commit FULL_GIT_COMMIT --comparison-repeats 2 --no-sync
```

Use the operation’s Help for the supported comparison repeat count and effective budget.

Standard full Evaluate with passing correctness
and complete per-Shape performance supports submit-kernel. Subsets, custom inputs and ABBA are
diagnostic and do not replace it. ABBA compares the current candidate with the specified baseline
commit; Runtime exports both source trees. There is no separate comparison tool.
SOL uses its official workload; Atrex-Bench-specific input/mode options do not apply to SOL.
Evaluate returns correctness and measured `latency_us_geomean`, `latency_us_arith_mean`, and
`latency_us_by_shape` (microseconds), plus measurement scope and diagnostics. ABBA returns these
latencies separately for baseline and candidate. No reference-relative speedup, normalization score
or improvement percentage is generated. `gateway_record_id` and `record_path` locate the saved
result; Kernel identities are Agent Git commit IDs. Raw Agate evidence remains in the private archive.
Omitted timing options inherit Campaign policy; explicit options are validated without silent
clipping. Query this tool's help for effective warmup, benchmark and timeout settings.

For a Shape subset, use the selector supported by this tool’s current Help. Choose the smallest
scope that answers the immediate question; run a standard full Evaluate before submission.
Read per-Shape correctness/errors as well as latency. A transport-completed evaluation may still
reject the candidate. Keep passing and failing Shape evidence distinct.

Read `.agents/skills/gpu-measurement/references/records.md` for Record lookup and Git source identities.
