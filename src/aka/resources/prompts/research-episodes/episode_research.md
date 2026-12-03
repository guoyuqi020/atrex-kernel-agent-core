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

2. **Delegate concurrent execution and Experiment logging to `idea-executor` subagents**:
   - Dispatch `idea-executor` subagents via the `Agent` tool (`subagent_type: "idea-executor"`).
   - **Concurrent execution is fully supported**: you may launch multiple `idea-executor` subagents
     in parallel in the same turn to explore distinct Ideas simultaneously! Assign each subagent a
     distinct worktree path under `scratch/worktrees/<slot>` (e.g. `scratch/worktrees/idea_a`,
     `scratch/worktrees/idea_b`) so each edits its own isolated Git worktree and runs GPU
     measurements concurrently via `--worktree scratch/worktrees/<slot>` without file or Git races.
   - **Non-greedy parent selection from `## Candidate archive` (global evolution, not just `HEAD`)**:
     You do NOT have to branch only from the single fastest global GeoMean commit (`HEAD`).
     Consult `## Candidate archive` in `PROGRESS.md` (which preserves `[top_geomean]`,
     `[shape_specialist]` per-shape Pareto winners, and `[arch_diverse]` hardware-primitive
     variants along with each commit's Git `children=` count and retained `wt:` path) and assign an
     explicit `base_commit` to each `idea-executor`:
     - **Exploit**: branch from `[top_geomean]` to deepen the current leader;
     - **Explore**: branch from (or `resume`) an `[arch_diverse]` or low-`children` historical
       commit using high-upside hardware primitives even if its current GeoMean is not #1 yet;
     - **Crossover**: pass a `[shape_specialist]` commit/worktree alongside `[top_geomean]` so an
       `idea-executor` merges complementary strengths (e.g. combining dataflow/primitives or adding
       shape-regime dispatch).
   - Give each `idea-executor` a crisp brief containing:
     - the assigned `idea_id`, unique `worktree` path (`scratch/worktrees/<slot>`), and explicit
       `base_commit` (plus any secondary reference commit/worktree for crossover),
     - the concrete architectural hypothesis & bottleneck to test,
     - untested target-hardware Wiki primitives/docs from `PROGRESS.md` to check or apply,
     - the current best Full-Evaluate latency and stop criteria (return once it delivers a `>= 5%`
       Full-Evaluate improvement, decisively falsifies the hypothesis, or hits `[PIVOT CHECK]`).
   - `idea-executor` owns editing code inside its own `scratch/worktrees/<slot>`, querying Wiki,
     running batched `command` probes + Full `evaluate`, and populating concise inline Experiments
     linked under `--idea-id <idea_id>`.

3. **Review handoffs, resume subagents when needed, submit winners, and keep worktrees**:
   - Keep `scratch/worktrees/<slot>` preserved on disk (do NOT delete subagent worktrees).
   - If a subagent's handoff shows a fixable bug, an incomplete test, or a promising direction worth
     pushing further, **resume that exact subagent** via `Agent(resume=...)` with targeted feedback
     so it continues directly in its preserved worktree and prior context.
   - When any subagent delivers a verified passing Full-Evaluate frontier improvement, its
     `best_kernel_commit_id` is already reachable in the shared Git repository: run
     `--kind submit-kernel` on `best_kernel_commit_id` (and optionally fast-forward or merge the
     winning commit into the main branch as the new base for subsequent Ideas).
   - Update Ideas (`--kind record-idea --id <idea_id> --status closed|paused|open --result ...`)
     only when strategic understanding changes; open new structurally distinct Ideas when an
     approach plateaus or hits `[PIVOT CHECK]`.
