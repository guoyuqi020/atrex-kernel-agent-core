# Experiment examples

Record only high-signal events (`architecture`, `milestone`, or `falsification`) using inline CLI
flags (`<= 600` chars content, `<= 120` chars title). Do not write note drafts into `scratch/`.

## Passing Full-Evaluate milestone

```bash
python3 tools/sandbox.py --kind record-experiment \
  --category milestone \
  --title "V-split with input reuse" \
  --change "Reused inputs per partition with a separate reduction pass" \
  --result "Full Evaluate passed; long shapes -19%, short shapes +4%" \
  --next "Gate split-K on sequence length >= 2048" \
  --gateway-record-id gateway-<actual-id-1>
```

## Decisive falsification (attempt-only vs. verified capability check)

```bash
python3 tools/sandbox.py --kind record-experiment \
  --category falsification \
  --neg-scope attempt_only \
  --title "Naive shared-memory padding exceeded occupancy cap" \
  --change "Added +8 stride padding per tile row" \
  --result "Dev probe regressed +14% due to active block drop" \
  --next "Check hardware-native swizzle primitives in Wiki before retrying" \
  --gateway-record-id gateway-<actual-id-2>
```

Use `--neg-scope capability_absent` ONLY when citing both a real `--gateway-record-id` and a
verified `--wiki-query-id` from the target-hardware Wiki; otherwise Runtime marks the claim
`attempt_only`.
<!-- ideas:start -->
The Idea's `design.md` holds the current synthesis across attempts; `tasks.md` holds planned work.
Link the attempt with `--idea-id` when it changes understanding or a task, without copying narrative.
<!-- ideas:end -->

Use repeatable `--gateway-record-id` flags for real Records. Do not copy full timing tables into
prose, and revise an existing record with `--id` instead of creating micro-probe records between
Full-Evaluate improvements.
