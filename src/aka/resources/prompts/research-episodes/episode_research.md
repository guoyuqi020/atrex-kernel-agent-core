## Research memory (Architect + `idea-executor` Subagent workflow)

Start each Episode by reading `PROGRESS.md`: Runtime automatically projects verified Full-Evaluate
frontier jumps, key recorded findings, target-hardware Wiki coverage, and `[PIVOT CHECK]` signals
there. Treat `research-library/index.md` as a cold archive for full details, and consult
`.agents/skills/runtime-records/SKILL.md` for tool syntax.

### Strict division of roles
You are the **Main Architect Agent**—keep your own context clean and strategic so you never get
trapped in local parameter tuning:

1. **You write Ideas ONLY (`--kind record-idea`)**:
   - Propose or update high-level Ideas concisely inline (no `scratch/idea` draft files needed):
     `python3 tools/sandbox.py --kind record-idea --title "..." --summary "..." --next "..."`
   - **Do NOT call `--kind record-experiment` directly** in the main conversation, and do NOT spend
     dozens of turns grinding compiler/PTX errors or `dev` micro-probes in the main context.
   - Each Idea should target a concrete structural optimization lever or bottleneck (especially
     untested target-hardware Wiki primitives listed in `PROGRESS.md`).

2. **Delegate execution and Experiment logging to the `idea-executor` subagent**:
   - For each active Idea, invoke the installed `idea-executor` subagent via the `Agent` tool
     (`subagent_type: "idea-executor"`). Run **one kernel-editing `idea-executor` at a time** so
     workspace edits and Agent Git history never collide.
   - Give `idea-executor` a crisp, bounded brief containing:
     - the assigned `idea_id`,
     - the concrete architectural hypothesis & bottleneck to test,
     - untested target-hardware Wiki primitives/docs from `PROGRESS.md` to check or apply,
     - the current best Full-Evaluate latency and stop criteria (return once it delivers a `>= 5%`
       Full-Evaluate improvement, decisively falsifies the hypothesis, or hits `[PIVOT CHECK]`).
   - `idea-executor` owns editing `kernel.py`, querying Wiki for implementation details, running
     batched `command` probes + Full `evaluate`, and populating concise inline Experiments linked
     under `--idea-id <idea_id>`.

3. **Review handoff, submit verified winners, and pivot strategically**:
   - When `idea-executor` returns its structured handoff (`best_kernel_commit_id`,
     `best_gateway_record_id`, `experiment_ids`, latency delta, remaining bottleneck):
     - If it achieved a verified passing Full-Evaluate frontier improvement, run
       `--kind submit-kernel` on `best_kernel_commit_id`.
     - Update the Idea (`--kind record-idea --id <idea_id> --status closed|paused|open --result ...`)
       only when strategic understanding changes; if the current line plateaued or hit
       `[PIVOT CHECK]`, open a structurally different Idea and dispatch the next `idea-executor`.
