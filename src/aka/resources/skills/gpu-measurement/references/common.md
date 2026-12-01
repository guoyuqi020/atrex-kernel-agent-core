# Shared Runtime rules

Use `python3 tools/sandbox.py` for target-GPU work. Local editing and API/import inspection are
allowed, but the host may lack the target GPU. Do not call Agate directly or obtain its credentials.
The Supervisor supplies hardware, evaluator inputs, credentials, infrastructure retries and persistence.
Use operation Help for effective options; do not transfer flags between tools or silently substitute
local defaults for the Campaign's settings.

Commit the complete candidate and keep Agent Git clean before a Kernel-bound request.
Its `kernel_commit_id` is the full Agent Git commit ID. Keep inputs unchanged while a request is in flight.

Follow the Session Prompt's suspension policy. When suspension is disabled, independent work may
continue. Collect the same invocation's receipt before using its result; use the backend's task/output
facility for background calls. Do not add shell timeouts or parallel duplicates. `--no-sync` controls
artifact synchronization, not whether the call waits for completion.

Remote jobs are stateless. Only uploaded inputs and returned artifacts are available across calls.
Runtime returns the canonical `operation/status/result` receipt and saves the same public result in
`records/<gateway_record_id>.json`, located by `record_path`. Read it using ordinary file/JSON tools
when needed; no second read is required just to recover the result. Source identities come from Git.
See [saved evidence](records.md) for lookup and peer history.

Inspect inner errors and correctness even when transport completed successfully. Preserve upstream
diagnostics; do not interpret an infrastructure failure as a candidate verdict. Runtime owns automatic
infrastructure retries. A lost connection does not prove that no Job ran: reconcile unknown outcomes
rather than starting a blind retry loop. Repair candidate compile, import or correctness faults.

<!-- evaluate:start -->
Only Evaluate requests are deduplicated, including ABBA: identical calls wait for active work or
reuse a normal terminal response, including candidate failures or missing metrics. Reuse does not
mean correctness passed. Infrastructure/Gateway failures do not prevent a later retry.
<!-- evaluate:end -->
Other enabled GPU operations execute afresh. Diagnostic probes and assembly/profiler observations
do not establish full-workload correctness or end-to-end performance.

For Atrex-Bench timing details, inspect the read-only workspace `atrex-bench/` source as needed;
run actual measurements through Runtime. Research recording and Kernel submission have separate Skills.
