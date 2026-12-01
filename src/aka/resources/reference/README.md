# Supervisor resources

This directory contains Supervisor-side workspace initialization, evaluator adapters, schemas and
packaging resources. It is not linked into the Agent workspace. The installed engineering constraints
come from `CLAUDE.md`; task-specific README and public inputs are projected separately.

The enabled measurement tool navigation is in `.agents/skills/gpu-measurement`.
Evaluate and Command have separate Skills (`.agents/skills/evaluate`, `.agents/skills/command`)
installed only when enabled; shared Runtime rules live in `gpu-measurement/references/common.md`.
Research and submission instructions are in `.agents/skills/runtime-records`, `.agents/skills/submit-kernel` and
`.agents/skills/kernel-wiki` when enabled. See the checkout's `docs/optional-light-modules.md` for visibility,
ownership and lifecycle. Legacy evaluator/report helpers here remain for controller and historical
artifact compatibility, not as additional Agent workflow stages.
