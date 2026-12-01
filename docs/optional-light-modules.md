# Light composition and optional research

AKA provides only Light orchestration. Public Agent, Task, Evaluation, Execution, Experiment
and Resources services are shared module owners; there is no Legacy launch profile.

| Profile | Agent boundary |
|---|---|
| `light` | Native process, capture enabled |
| `light-sandbox` | Bubblewrap, capture enabled |

Bubblewrap requires Linux. On macOS use a Lima VM or native execution. Proc mode is
`private` or `host`; Aone Sandbox requires `host`. Final-source policy is independent of
this boundary: Fast, Performance and Ultra work with either profile.

## Independent Wiki execution

GPU Wiki is enabled by default in both profiles. To disable Wiki queries and their
Agent-facing tools and Skills, set `wiki: false` in the Workflow composition patch:

```json
{
  "api_version": 1,
  "patches": [{"id": "workflow", "config": {"wiki": false}}]
}
```

Include any other intended Workflow options in the same patch. Mounted reference
directories remain available regardless of this setting.

## Research and parallel search

Idea and Experiment are disabled by default. Select them in a composition patch:

```json
{
  "api_version": 1,
  "patches": [{"id": "workflow", "config": {
    "tool_modules": ["ideas", "experiments"],
    "search": {"trajectories": 3, "epochs": 5, "episodes_per_trajectory": 1,
               "max_parallel_episodes": 3, "synchronization": "asynchronous"}
  }}]
}
```

An empty `search` object selects serial execution. Use `synchronous` to publish at an Epoch
barrier. Role specialization is disabled by default. Each patch replaces the selected
module configuration, then applies module defaults; when patching Agent isolation, preserve
all intended Agent options explicitly.

```bash
aka optimize --repo-root /path/to/aka --profile light --patch /path/to/research.json \
  --problem /path/to/atrex-bench/data/operator --workspace-base /path/to/runs \
  --platform L20N --optimization-mode ultra --framework cuda --max-iters 5
```

Research history lives in the Campaign library. Each Agent sees its own revisions immediately
and peer revisions according to the publication watermark. Peers can derive new entries but
cannot revise another owner's entry. Records referenced by visible research become visible
with that research, subject to exact source availability. All measurements use one central
Campaign store; projections are not independent authorities.

See [design](design.md), [runtime](supervisor-runtime.md), and the
[launch Skill](../skills/atrex-aka-light/SKILL.md) for lifecycle and operator intake.

Request errors expose `error.next_action` and field-level `issues`. A `recovery` array is used only for additional structured data such as a Record path or command, without duplicating that instruction.

## Research documents

The research module and identity are now named Idea: use `tool_modules: ["ideas", "experiments"]`,
`record-idea`, `idea_id`, and `research-library/ideas/`. Older Direction configuration is not a
new-launch alias. This change does not migrate existing Campaigns; use matching code when resuming
an older Campaign.

Agents edit Markdown drafts and publish them with `--document`; `--id` saves the next version.
Idea labels `open`, `paused`, and `closed` are reversible and do not restrict editing or execution.
Experiment links can be changed or cleared. Published versions, frozen attachments and measurement
evidence remain immutable. Optional Claim Review is advisory; final-source submission policy is
unchanged. See the [research document contract](../src/aka/resources/skills/runtime-records/references/journal.md).

### Idea document sets and attempt logs

An Idea can be saved with `record-idea --directory scratch/idea`: `proposal.md` is required;
`spec.md`, `design.md`, and `tasks.md` are optional. They describe motivation, validation constraints,
implementation branches, and next work respectively. The task's authoritative contract is unchanged.
Files need not be completed before implementation. Directory updates replace the whole authored set
in a new immutable `vN`; `--base-revision N` detects stale edits. JSON contains metadata and document
filenames, not duplicated prose. Review receives all authored documents when enabled.

Experiments are attempt logs, not independent plans or lifecycles. One task can have several attempts,
including failures and unresolved findings. Linked versions are published at
`research-library/ideas/<idea_id>/experiments/<experiment_id>/vN/`; unlinked versions remain at
`research-library/experiments/<experiment_id>/vN/`. Reassociation creates a new version and preserves
older versions at their original locations. Follow the returned document path or current index.
The central catalog still assigns stable IDs for ownership, revisions and shared evidence.

The library index navigates Ideas and unassociated attempts; each Idea's `attempts.md` lists all
currently linked visible attempts. Neither list filters on success or Review. Visibility watermarks,
owner-only edits, archived attachments and immutable Gateway Records continue to apply.
