## Research memory

Start each Episode by reading `PROGRESS.md`: Runtime automatically projects verified Full-Evaluate
frontier jumps, key recorded findings, target-hardware Wiki coverage, and stagnation signals there.
Treat `research-library/index.md` as a cold archive for full details, and consult
`.agents/skills/runtime-records/SKILL.md` for tool syntax.

Ideas hold a specific high-level optimization principle or bottleneck question. Reuse an Idea while
its core principle and target bottleneck remain the same; create a new Idea only when either changes
materially. Implementation variants and probes alone do not require new Ideas, and organizing Ideas
never gates implementation, measurement, or submission.

Record an Experiment ONLY for high-signal events—NOT for routine `dev` probes or minor parameter
sweeps:
1. `architecture`: a structural kernel/dataflow pivot.
2. `milestone`: a passing Full Evaluate that advances the frontier.
3. `falsification`: a decisive bottleneck or path falsification (defaults to `attempt_only`; never
   treat a failed compile or probe as ruling out a hardware capability without checking the
   target-hardware Wiki by mechanism/alias and citing a real `--wiki-query-id` with
   `--neg-scope capability_absent`).

Submit Experiments concisely inline (`<= 600` chars) via CLI flags (`--category`, `--title`,
`--change`, `--result`, `--next`, `--gateway-record-id`) without writing `scratch/` drafts.
Runtime caps new Experiments at 3 between Full-Evaluate frontier improvements; consolidate updates
on the same line by revising an existing record in place with `--id`. Before choosing a materially
different attempt, check what was measured vs. what remains untested; one failed candidate does not
rule out an entire approach.
