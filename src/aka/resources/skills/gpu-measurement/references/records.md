# Read saved measurement evidence

Runtime projects every visible result as `records/<gateway_record_id>.json`. Read and search those
flat files normally. Exact Kernel source is ordinary reachable Git history.

Runtime measurement calls print the complete canonical public result and save the same result as a
Record. Environment discovery is also archived, without becoming correctness evidence. Query a saved
measurement Record locally without another GPU request when later work needs persisted evidence:

```bash
RECORD="records/${GATEWAY_RECORD_ID}.json"
python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["result"]["correct"])' "$RECORD"
python3 -c 'import json,sys; print(sorted(json.load(open(sys.argv[1]))["result"]))' "$RECORD"
```

Complete streams use the stable `result.stdout` and `result.stderr` fields in both the returned result
and the saved Record.

| ID | Meaning | Use |
| --- | --- | --- |
| `gateway-…` | One saved measurement operation | Measured evidence, result reader, research evidence links |
| full Git commit ID | Exact committed Kernel source; exposed as `kernel_commit_id` | Source reader, measurement index, peer Git history |
| `idea_…` | High-level research idea | `PROGRESS.md`, `research-library/ideas/<idea_id>/vN/idea.json`, Idea updates |
| `experiment_…` | Concrete test and interpretation tied to measurement IDs | `research-library/experiments/<experiment_id>/vN/experiment.json`, research document revisions |

Agate Job IDs cannot replace these IDs.

Each projected file contains the same public result returned by a new measurement:
`operation`, `status`, `result`, `gateway_record_id`, and `kernel_commit_id` when Kernel-bound.
ABBA uses `operation: evaluate` with `result.comparison`, `candidate_kernel_commit_id`, and
`baseline_kernel_commit_id`.
Operation names follow the enabled Runtime tools listed by `tools/sandbox.py --help`.
Parse a measurement command's whole stdout as one canonical Runtime result.
Custom commands preserve probe text in `result.stdout`/`result.stderr` and their process `exit_code`.
Its Kernel is the workspace snapshot, not proof the probe measured it.

Inspect `status` (`completed`, `failed`, `cancelled`) and, for Evaluate, `result.correct`.
An evaluator can complete with a rejected Kernel. Private request/options/input hashes are never
included. Search the flat files for a commit ID to enumerate its measurements. Use Git to inspect,
branch from, restore or compare the corresponding source.

Use returned IDs, not these illustrative examples. Shape parameters are public through
`shapes.json` only in exposed mode; in hidden mode every Shape ID is opaque. Profile duration and
Evaluate latency are different measurements; a diagnostic cannot establish untested performance.
When checking out an older Kernel, inspect its matching saved measurements and reachable Git
source. Research interpretation and Review labels do not replace exact-commit evaluation evidence.
Read `.agents/skills/submit-kernel/SKILL.md` when ready to submit.

## Continue a measured peer Kernel


Epoch sharing imports exact peer Git history through remote-tracking refs such as
`atrex/T2`. Keep or commit local work before switching. Inspect or continue the
peer source with normal Git:

```bash
git log --oneline --decorate atrex/T2
git diff HEAD atrex/T2
git switch -c explore/t2 atrex/T2
```

The checked-out commit is the Kernel ID. Switching source does not assert correctness, performance,
or acceptance; evaluate the resulting clean HEAD normally. Legacy evidence whose original Git object
is unavailable stays private to Supervisor recovery and is not projected as reusable Agent evidence.


## Per-Shape accepted-submission Pareto

```bash
# Read root PROGRESS.md for the Research Board and per-Shape frontier.
```

The Pareto section of Runtime-managed root `PROGRESS.md` takes no IDs and submits no GPU work.
It includes only commits accepted by `submit-kernel` that also have eligible full Evaluate evidence.
`best_by_shape` maps each Shape ID to
`kernel_commit_id`, `gateway_record_id`, and `latency_us`;
`winner_kernel_commit_ids` lists the distinct winning sources; `shape_count` counts returned Shapes;
`evaluation_count` counts eligible full Evaluations, not distinct Kernels. With no eligible history,
the map and list are empty and both counts are zero. Open the cited Record file and Git commit directly.

Only completed, passing standard full Evaluations for accepted submissions in this Campaign count,
across Episodes and imported peer lineages. An Evaluate without an accepted submission remains in
`records/` but does not enter Pareto. Custom-input, Shape-subset, correctness-only, ABBA, Profile and
Dev results do not count. Failed, incomplete and invalid records are excluded.
The projection remains available with research recording disabled. Equal latencies break ties by
Kernel commit ID, then Record ID. These are observed minima, not a statistically confirmed bound or a
single Kernel that achieves every minimum; combining implementations requires a new full Evaluate.
