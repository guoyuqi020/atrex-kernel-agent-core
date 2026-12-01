# Experiment example

An Experiment is a short historical note about one implementation attempt, probe or test.
Illustrative content for `scratch/experiment.md`; replace evidence placeholders with real IDs.
Headings are optional.

```markdown
# V-split with input reuse

Change: reuse inputs within each partition and combine outputs with a separate reduction kernel.
Measurements: gateway-<actual-id-1>, gateway-<actual-id-2>.

Observed:
- Correctness passed for the measured scope.
- Long sequences improved; short sequences regressed.
- Reduction and extra-read costs have not been measured separately.
```

Record what was actually tried, the evidence, and the observation or failure. A short local
interpretation is useful when it clarifies the result; no complete causal explanation is required.
Do not fill in a new goal, full design, remaining-branch inventory or next-step plan just to save
an attempt. Evidence may be absent for an unmeasured note; say what remains unverified.
<!-- ideas:start -->
The Idea's `design.md` holds the current synthesis across attempts; `tasks.md` holds planned work.
Link the attempt there when it changes understanding or a task, without copying its narrative.
<!-- ideas:end -->

Use repeatable `--gateway-record-id` flags for zero or more real Records and `references` in a
JSON request to freeze supporting notes or scripts. Do not copy complete timing tables into prose.
Default to a new Experiment for another trial, including changes to parameters or test method.
Correct an existing record only for inaccurate text, evidence links or omitted already-obtained
results. Save this result without waiting for the next trial.
