---
name: submit-kernel
description: Submit an evaluated Kernel commit for final-source review, or revise a submission after feedback.
---

# Submit a Kernel

Submit when you judge a commit ready as a final implementation for the selected mode.
It needs a passing standard full Evaluate for that exact commit with complete per-Shape
performance data. Subset, custom-input and ABBA results do not replace this evidence.
Research documents are not required. Submission does not end the Session or change Agent Git.

Fast permits declared reproducible compute libraries and does not launch the independent
final-source Reviewer. Performance requires self-authored core compute with Agent-selected DSL.
Ultra additionally requires the configured DSL. Read the current workspace policy for details.

Use `python3 tools/sandbox.py --kind submit-kernel --help` for the current request contract.


```json
{"kernel_commit_id":"0123456789abcdef0123456789abcdef01234567"}
```

```bash
python3 tools/sandbox.py --kind submit-kernel --request-file scratch/kernel-submit.json
```

The commit may be current HEAD or another commit reachable from local/imported Agent refs. Run a
standard full Evaluate for that exact commit first. The response contains the stable
`submission_id`, immutable `revision`, `accepted`, `evaluation_evidence`, per-policy status and
actionable diagnostics. Submission reuses the saved result and launches no new evaluation.

The first call creates `v1`. Rejection does not alter Git or roll back source. Repair and fully
evaluate a new commit, then revise the same Submission with:

```json
{
  "submission_id": "submission-0123456789abcdef0123456789abcdef",
  "kernel_commit_id": "fedcba9876543210fedcba9876543210fedcba98"
}
```

Each revision receives a fresh immutable `vN`; the independent Reviewer resumes its prior Session
while rechecking the complete current candidate. An accepted older revision remains accepted if a
later revision fails. Replaying the same commit with unchanged evidence and decision is idempotent.
Omit `submission_id` only to create a distinct Submission. The Supervisor retains every revision,
Review conversation and token receipt privately for audit. A normal Session exit ends the Episode.
