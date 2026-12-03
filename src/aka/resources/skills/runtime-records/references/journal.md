# Optional research fields and sharing

Use `--document FILE.md` for ordinary writing. For attachments or structured fields, use
`--request-file FILE.json` instead. Creation requires `name` and nonempty Markdown `content`;
a revision supplies its existing ID and only the fields to change. See the operation's `--help`
for the authoritative schema. Examples below are illustrative, not real evidence IDs.

## Ideas

```json
{"name":"Parallelize with input reuse","content":"# Idea\n\nReuse-preserving partitioning remains untested.","gateway_record_ids":[]}
```

Idea requests can instead supply `documents`, an object mapping `proposal.md` and optional
`spec.md`, `design.md`, `tasks.md` to Markdown text. Do not combine `documents` with `content`.
`--directory` constructs this object. It replaces the entire document set in the next version;
omitting `documents` preserves it. `content` edits just the proposal of a directory-based Idea.
Optional `base_revision` rejects edits based on a different current revision.

Use `idea_id` to revise. Optional `status` is `open`, `paused` or `closed`.

## Experiments

Prefer inline CLI flags (`--category`, `--title`, `--change`, `--result`, `--next`,
`--gateway-record-id`, `--neg-scope`, `--wiki-query-id`) without writing draft files to `scratch/`.
Content is capped at 600 characters and title at 120 characters. When using `--request-file`, the
equivalent JSON shape is:

```json
{"category":"milestone","name":"Reuse-preserving split trial","content":"Change: split-K reuse.\nResult: Full Eval 310 us (-18%).\nNext: test async double buffer.","gateway_record_ids":[]}
```

Omit `experiment_id` to create a new high-signal record (`architecture`, `milestone`, or
`falsification`; Runtime caps new records at 3 between Full-Evaluate frontier improvements). Use an
existing `experiment_id` (`--id`) to revise or consolidate ongoing trials on the same line.
<!-- ideas:start -->
Optional `idea_id` links any visible Idea; use null (or `--idea-id none`)
to detach. Omission preserves the association. Linking does not transfer ownership.
<!-- ideas:end -->

Optional fields:
- `category`: `architecture`, `milestone`, or `falsification`.
- `neg_scope`: `attempt_only` (default for `falsification`) or `capability_absent` (requires a real
  `gateway_record_id` and, when Wiki is enabled, a verified `wiki_query_id`; otherwise downgraded to
  `attempt_only`).
- `references`: workspace-relative files/directories frozen as attachments with this version.
- `implementation`, `intent`, `interpretation`: structured prose when useful; inline fields are sufficient.
- `next_step`: optional historical context, `{ "action": "...", "reason": "..." }`, or null to clear. Do not fill this merely to complete a record.
- `expectations`: `{scope, prediction, observation, assessment}` rows; assessment is
  `met`, `missed` or `unresolved`. Observations and explanations are distinct.
- `wiki_usage`, `wiki_query_ids`, `wiki_usage_status`: source attribution per the tool schema.

Evaluate/Command may include optional `--predictions` with a JSON array of `{scope, prediction}`
before execution. Citing the resulting Gateway Record imports its frozen forecasts automatically.
Without that record, describe expectations as retrospective. New interpretations cannot rewrite
an original forecast's timing or wording. No additional measurement is required to record uncertainty.

## Evidence, versions and visibility

`gateway_record_ids` accepts zero or more real Gateway IDs. Omission on revision retains links;
`[]` clears current links without deleting history or evidence. Markdown may also cite documents.
Save returns the ID, revision, `document_path` and metadata `archive_path`.
The greatest visible numeric `vN` is current. The Markdown is the authored body; its sibling JSON
contains metadata, associations and evidence links without duplicating that body.

Only owners revise documents. Synchronous sharing exposes peer versions at Epoch boundaries;
asynchronous sharing publishes immediately. Indexes obey the same visibility watermark.
Cited Records follow visible documents. Review quality does not filter sharing; failed and tentative
attempts remain visible. Review is off by default and saving reports recorded/review skipped.
If enabled, findings annotate the saved version; unsupported or unavailable Review does not reject it.

Saving does not change the scratch draft, Agent Git or Session. No automatic draft scan is performed.

<!-- experiments:start -->
## Correct an Experiment

Revise an existing Experiment in place (`--id EXPERIMENT_ID`) to correct text/evidence links or to
consolidate follow-up trials on the same branch before a new Full-Evaluate frontier improvement.
<!-- ideas:start -->
Maintain the current synthesis in the Idea's `design.md`. Associating an unlinked attempt later
only changes its association; its body need not change.
<!-- ideas:end -->

Update inline without creating a `scratch/` draft:

```bash
python3 tools/sandbox.py --kind record-experiment --id EXPERIMENT_ID \
  --result "Updated Full Evaluate: 295 us across all shapes" \
  --gateway-record-id gateway-...
```

The title, category, evidence and association are preserved when omitted. Explicit evidence lists
replace current links; include all links that should remain. Old versions are retained. Only owners
revise.
<!-- experiments:end -->
