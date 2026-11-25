# Idea document example

Create `scratch/reuse-split/proposal.md`:

```markdown
# Increase decode parallelism while preserving KV reuse

Long-KV decode exposes too few work units. Explore parallel partitions that retain input reuse.
The goal is lower end-to-end latency, including reduction.
```

Add the following files only when useful; implementation need not wait for them.

`spec.md`:
```markdown
Use the problem's existing correctness and input requirements unchanged.
Check long-sequence latency and short-sequence regressions with the official evaluator.
A faster main stage alone does not establish end-to-end benefit.
```

`design.md`:
```markdown
Compare duplicated-read partitions with reuse-preserving partitions.
The first trial regressed after reduction; that does not rule out the reuse-preserving branch.
The relative costs of extra reads and reduction remain unknown.
```

`tasks.md`:
```markdown
- [x] Test the duplicated-read minimum implementation. See the actual attempt's ID.
- [ ] Build the smallest reuse-preserving end-to-end variant.
- [ ] Measure reduction cost and short-sequence behavior.
```

```bash
python3 tools/sandbox.py --kind record-idea --directory scratch/reuse-split
# After reading and editing the latest visible version:
python3 tools/sandbox.py --kind record-idea --directory scratch/reuse-split --id IDEA_ID --base-revision 1
```

<!-- experiments:start -->
Each actual trial is an Experiment under this Idea: method, outcome, uncertainty and optional
Gateway evidence links. Several attempts can address one task. Record failed and unresolved attempts
without inventing a conclusion or closing the Idea. New trials get new attempt IDs; keep the old ID only for correcting that record.
<!-- experiments:end -->

Update design when understanding changes and tasks when the next action changes. Do not duplicate
measurement tables or attempt narratives in every file. No file-completion gate or extra Review applies.

## Reuse or create another Idea

For the parallelism-and-reuse Idea above, different split counts, duplicated versus shared reads,
and reduction variants are attempts within the same question. A probe measuring reduction cost
also belongs there. Record what happened without creating an Idea for each trial.

If this work exposes uncoalesced output stores and the next approach is to coalesce output writes,
create a separate Idea for that bottleneck. Its proposal can cite the earlier Idea and the
Experiment that exposed it. Both Ideas may use the same Kernel commit; neither needs to be closed
before the other is explored.

Likewise, after a GDN V-split succeeds, tuning its partition and reuse strategy stays within the
V-split Idea. Moving beta scaling between compute groups to shorten a serial dependency chain
addresses a different principle and bottleneck: give it a new Idea linked to the V-split findings,
rather than changing "increase parallelism through V-split" into "all remaining GDN optimization".
These are scope examples, not required strategies or a quota of Ideas.
