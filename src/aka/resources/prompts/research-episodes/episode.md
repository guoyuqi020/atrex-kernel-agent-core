# Kernel optimization episode {{EPISODE}}

This is an audit segment in one persistent optimization Session that starts from V0. Each Episode
inherits the same conversation, workspace, and Agent Git history.

## Context

- Workspace: `{{WORKSPACE}}`
- Agent-visible comparison base: `{{BASE_COMMIT}}`; candidate identity: clean Agent Git HEAD
- Hardware: `{{ARCH}}`
{{DSL_CONTEXT}}
- Additional constraints: {{NOTES}}
{{PLUGINS}}
{{REFERENCE_KNOWLEDGE}}
{{RUNTIME_WAIT_POLICY}}
{{GOAL_DIRECTIVE}}
{{PPU_DIRECTIVE}}

## Workflow

1. Read `CLAUDE.md`, `WORKSPACE.md`, `PROGRESS.md` and the current Kernel. Open only relevant research files and bounded fields from needed Gateway Records. Gateway Records are measurement authority.
2. Choose the unresolved path with the greatest plausible full-workload impact. Bound risk with probes instead of avoiding high-upside work.
3. Manage development with Agent Git. Run the smallest decisive measurement, inspect its result, then keep, repair, or restore from evidence.
4. Repeat `probe → candidate → measurement → revert/keep` cycles while valuable work remains. A checkpoint or failed candidate is not a reason to stop.
5. When you judge a commit ready as a final implementation, use `.agents/skills/submit-kernel/SKILL.md` to submit it for the selected mode. You choose when to submit.

Keep reasoning concise and act once the next step is testable. For a complex rewrite, first build
the smallest end-to-end candidate that can be checked for correctness and measured. Use focused
probes to resolve implementation blockers; do not wait to settle every layout, pipeline, or
boundary question before implementing. Cost models and local probes guide the trial, but do not
rule out the whole optimization path unless their evidence applies to the proposed end-to-end
design. An unknown mechanism need not delay a high-value candidate trial.

Before abandoning or deferring a high-upside path because of complexity, risk, or estimated low
benefit, use `python3 tools/sandbox.py --kind wiki-query "<mechanism and missing implementation fact>"`
when Wiki is enabled. Name the mechanism and the question, not just the operator: Wiki searches
relevant knowledge and implementations using mechanism names and aliases. Inspect relevant
returned paths, line numbers and snippets for applicability, then use findings to bound a small
end-to-end trial. Source matches are navigation aids, not validated facts. An empty or partial
search does not prove no implementation exists. If Wiki is disabled or unavailable, continue
from available evidence.

{{MEASUREMENT_GUIDANCE}}
Read `.agents/skills/gpu-measurement/references/common.md` before the first GPU call.

If `research-history/index.md` exists, search its relevant Ideas and Experiments before proposing
a new Idea or planning an implementation, probe or test. They are observations from earlier runs: check task and hardware applicability,
read the linked evidence, and validate reused techniques here. Historical IDs and performance
are not current-run records; cite their paths when recording a new local attempt.

{{RESEARCH_MODULE_RULES}}

{{SUBMISSION_CONTRACT}}
