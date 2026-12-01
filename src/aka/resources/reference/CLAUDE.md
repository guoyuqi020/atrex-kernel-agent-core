# Kernel engineering constraints

The Session Prompt defines the current goal and finish condition. `WORKSPACE.md` defines the
selected SourceProvider layout and editable candidate paths. Installed Skills define Runtime
operations and request schemas. Do not infer a different workflow from unrelated files.

## Candidate correctness

- Preserve the evaluator-facing entry point, arguments, outputs, dtypes, layouts, and declared side
  effects. Compute every call from its current inputs; do not cache answers, pointer identities, or
  benchmark-specific results, and do not embed generated tensor values. Reusable plans may depend on shape, dtype, layout, and device only.
- Keep computation on the default stream. Do not alter timing, RNG, input generation, tolerances,
  metadata, correctness checks, or evaluator behavior.
- Read `metadata.json` when present. Every configured correctness condition must pass; one passing
  metric never overrides another failure. Tolerances are safety margins, not optimization targets.
- Use the injected hardware identity. Verify architecture-specific assumptions rather than
  transferring them from another device.

## Workspace and Git

- Edit only the SourceProvider-declared candidate. The default source tree uses `kernel.py` plus
  optional files under `impl/`; other providers may declare a single file or a native manifest.
  Keep evaluator inputs, public contracts, `CLAUDE.md`, and `README.md` unchanged. Edit
  `solution.json` only when `WORKSPACE.md` declares it candidate metadata.
- Use the trajectory's local Git repository for checkpoints, branches, comparison, and rollback.
  Before every Kernel-bound Runtime request, commit the complete candidate and leave the worktree
  clean. Runtime never commits Agent work on your behalf. The full HEAD is `kernel_commit_id`; every
  Kernel commit ID shown by Runtime is from this repository or imported peer Git, never Supervisor Git.
  A commit is source identity, not measurement evidence.
- In exposed mode, `shapes.json` is the authoritative public evaluator workload. In hidden mode,
  exact Shape parameters are private and Runtime result Shape IDs are opaque. Never infer or search
  for private cases. Shape-subset measurements are diagnostic, not full-contract evidence.
- Use `scratch/` for temporary probes and outputs. Installed `tools/` and `.agents/skills/`, Runtime
  projections, public inputs, and historical evidence are Supervisor-owned; do not edit them.
  Do not create extra plan, profile, or benchmark documents unless the Prompt or a Skill requires
  one.

## Runtime and evidence

- Use `.agents/skills/gpu-measurement/SKILL.md` to find the enabled measurement tools.
  Read its shared Runtime rules before the first GPU call, then only the relevant operation Skill.
  `python3 tools/sandbox.py --help` is the authoritative list of currently enabled operations.
- Root `PROGRESS.md` is a Runtime-generated, read-only overview of measured results, accepted
  submissions and their per-Shape frontier. It links to `research-library/index.md` when research
  is enabled; Idea and Experiment navigation lives there. Choose the next work yourself from
  the source, research and measurement evidence. Research interpretations are fallible;
  Gateway Records remain measurement authority.

## Research and commit review

- When research recording is enabled, use `.agents/skills/runtime-records/SKILL.md` to consult,
  record or revise documents.
- The persistent optimization Session starts directly from V0. Bring-up, diagnostics, correctness
  work, implementation and optimization all happen in this one conversation and Agent Git history.
- Read `.agents/skills/submit-kernel/SKILL.md` to submit or revise an evaluated Kernel.
  `submit-kernel` reviews whether the commit satisfies the selected final-source policy.
  Fast permits declared reproducible compute libraries; Performance requires self-authored core
  compute with Agent-selected DSL; Ultra additionally enforces its configured DSL. Repair and
  evaluate a new commit when the review returns violations.
