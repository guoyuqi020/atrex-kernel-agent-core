---
name: runtime-records
description: Consult research memory, maintain an Idea, or record an experimental attempt.
---

# Research

## Consult prior work

Read `PROGRESS.md` first: Runtime automatically maintains a bounded factual digest of verified
Full-Evaluate frontier jumps, key findings, target-hardware Wiki coverage, and stagnation checks.
Treat `research-library/index.md` as a cold archive when you need the full text or evidence links of
an earlier record.
<!-- ideas:start -->
For a known Idea, its `attempts.md` indexes linked Experiments, including failures and tentative
results. Read only the specific documents you need before choosing a different attempt.
<!-- ideas:end -->
Indexes are navigation, not summaries. Gateway Records are measurement authority; research
interpretations can be corrected. Review labels do not rank optimization opportunities.

If `research-history/index.md` exists, search it before proposing an Idea or planning an Experiment.
Use bottleneck, mechanism and implementation aliases to locate relevant prior attempts. Check what
was measured, what remains untested and whether the task/hardware match; do not treat one failed
implementation as disproving the whole idea. This is a reading aid, not an additional lifecycle gate.
The index points to immutable packages from earlier Campaigns.
Each package preserves versioned documents, attachments and available referenced Gateway Records
under its own `records/`. Read its `manifest.json` for origin and missing evidence. Historical IDs
are scoped to the package: cite the document path, create a local Idea/Experiment when appropriate,
and do not pass historical IDs to mutation tools. Remeasure reused implementations in this Campaign;
historical results do not satisfy `submit-kernel` evidence requirements.

## Ideas

An Idea holds a specific high-level optimization principle or bottleneck question. The overall
assignment (for example, "optimize this attention kernel on this GPU") is too broad to distinguish
Ideas within the work.

- Reuse the Idea while its core principle and target bottleneck remain the same. Different
  implementations, parameter choices, data layouts and diagnostic probes can explore that Idea;
  one successful or failed attempt need not exhaust it.
- Create a new Idea when the main optimization principle or target bottleneck changes materially,
  even if it builds on the same candidate or was discovered while pursuing an earlier Idea.
  Mention the earlier Idea's ID or document link to preserve the connection; do not broaden the
  earlier proposal just to absorb the new question.
- Revise an Idea to refine its understanding, evidence and remaining branches within that scope.
  A new measurement, Episode or Experiment alone does not require a new Idea.

There is no target Idea count. One Idea is enough when the work remains within one question;
several are useful when genuinely different approaches emerge. Recording or splitting an Idea
never gates implementation, measurement or submission, and need not precede an exploratory probe.
Prefer concise inline flags without writing `scratch/idea` drafts:

```bash
python3 tools/sandbox.py --kind record-idea \
  --title "Hardware async tensor pipeline with swizzled SMEM" \
  --summary "Overlap global-to-shared loads with compute using target-hardware async copy and conflict-free swizzle" \
  --next "Prototype single-stage async pipeline and verify >= 5% speedup on Full Evaluate"
```

When both Ideas and Experiments are enabled, the Main Agent writes/updates Ideas only and delegates
implementation, GPU measurements, and linked Experiment recording (`--idea-id <idea_id>`) to the
`idea-executor` subagent.

Optional `--directory` (with `proposal.md` and optional `spec.md`/`design.md`/`tasks.md`) remains
supported when a multi-document Idea is genuinely helpful, and `--document` updates the proposal.
Do not restate or weaken the authoritative problem contract.

`open`, `paused` and `closed` are optional, reversible labels. There is no start/finish protocol.
See the [Idea example](references/idea-example.md) for a document that accumulates understanding
and remaining branches. Its headings are illustrative, not required.

## Experiments

Record an Experiment ONLY for high-signal events—NOT for routine `dev` probes or micro-parameter
sweeps:
- `architecture`: a structural kernel/dataflow change or pivot.
- `milestone`: a passing Full Evaluate that advances the frontier.
- `falsification`: a decisive bottleneck or path falsification.

Keep every Experiment concise (`<= 600` chars content, `<= 120` chars title) and submit directly
with inline CLI flags—do NOT write note drafts under `scratch/` (keep `scratch/` strictly for
temporary build/probe scripts):

```bash
python3 tools/sandbox.py --kind record-experiment \
  --category milestone --title "Vectorized coalesced loader" \
  --change "Switched GMEM load to 128-bit vectorized path with swizzled SMEM" \
  --result "Full Evaluate passed at 312 us (-24% vs 410 us baseline)" \
  --next "Test double-buffered async pipeline across K-tiles" \
  --gateway-record-id gateway-...
```

Runtime caps new Experiments at 3 between Full-Evaluate frontier improvements. When iterating on
the same line before a new Full-Evaluate gain, revise the existing Experiment in place with
`--id experiment_...` instead of creating new records.

For `--category falsification`:
- `--neg-scope` defaults to `attempt_only` (only this specific implementation attempt failed).
- Use `--neg-scope capability_absent` ONLY after querying the target-hardware Wiki by mechanism or
  alias and citing both a real `--gateway-record-id` and a real `--wiki-query-id`. Without those,
  Runtime automatically downgrades the record to `attempt_only` (`[ATTEMPT_ONLY]`) so an unverified
  probe never locks out a viable hardware feature.

Add `--gateway-record-id gateway-...` for each relevant measurement, including failures.
Evidence is optional for unmeasured notes; distinguish those from measured conclusions.
<!-- ideas:start -->
Optionally add `--idea-id idea_...`. You may link a visible peer Idea without editing it;
linking can happen later, and no association is inferred automatically. Linked attempts live under
`research-library/ideas/<idea_id>/experiments/<experiment_id>/vN/`; unlinked attempts live under
`research-library/experiments/<experiment_id>/vN/`. Follow the index for the current location.
A task may link several attempts; checking off a task does not replace their results or evidence.
<!-- ideas:end -->
See the [Experiment example](references/experiment-example.md) for concise inline examples.
<!-- ideas:start -->
Keep any cross-attempt synthesis in the Idea's `design.md` and planned work in `tasks.md`.
An Experiment preserves only the concise decision signal, not a duplicate of those documents.
<!-- ideas:end -->

<!-- experiments:start -->
Use `--id EXPERIMENT_ID` to revise an existing Experiment in place when correcting text/evidence or
consolidating ongoing trials on the same line. Read [corrections](references/journal.md#correct-an-experiment) only when needed.
<!-- experiments:end -->

<!-- ideas:start -->
## Update an Idea

Follow the index to the latest visible version. Copy its authored files into scratch, edit what
changed, and save with `--directory`, `--id` and `--base-revision N`. For a single Markdown document,
use `--document` and the same ID. Do not copy generated metadata or attempt history into the draft.
Only owners can edit; reconcile a newer version before saving. Update design when understanding
changes and tasks when the next action changes, not merely because another attempt was recorded.
<!-- ideas:end -->

Published documents are read-only. Markdown holds the body; JSON holds metadata. Every save
preserves the previous immutable version.

Read [optional fields and sharing](references/journal.md) when attaching files, changing links,
recording frozen predictions, or using structured fields. Use the operation's `--help` for its
current schema. Recording never gates implementation, measurement or submission.
Claim Review is off by default; enabled Review adds advisory findings, not permission to proceed.
