## Research memory

Start each Episode by reading `PROGRESS.md`: Runtime automatically maintains a concise digest of
verified Full-Evaluate frontier jumps, key recorded findings, target-hardware Wiki coverage, and
stagnation signals there. Use `research-library/index.md` only as a cold archive when you need full
details from an earlier record, and `.agents/skills/runtime-records/SKILL.md` for tool syntax.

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
on the same line by revising an existing record in place with `--id`. Recording never blocks
implementation, measurement or submission.
