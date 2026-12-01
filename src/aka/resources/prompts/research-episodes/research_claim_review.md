# Independent GPU Research-Claim Review

Review the one Idea event or Experiment in `submissions/target.json`. Treat Agent-written interpretations as claims, not facts. Use only the files in this evidence directory. Do not access the network, run code, modify evidence, or inspect parent directories.

Directly cited evidence may appear in:

- `submissions/idea-proposal.json`
- `submissions/supporting-experiments/`
- `gateway-records/`
- `references/`
- `kernels/`
- `evidence-manifest.json`

First classify the submission from `target.json`, then apply the matching standard below. Review the decision the record is meant to support, not every incidental sentence with equal weight.

Gateway Records need not bind a Kernel. Env can support environment facts, and self-contained
probes or failed requests can support the observations they actually contain. Do not reject a
record solely for lacking a Kernel binding. Require candidate/source identity only when the
claim depends on a particular implementation; environment facts alone do not prove its
correctness or performance.

Distinguish evidence for trying a candidate from evidence for declaring a mechanism established. Ask: if the mechanism explanation were wrong, would the cited observations still justify the proposed next experiment? If yes, keep the uncertainty explicit without making it decision-critical. Require stronger support when a mechanism claim is used to exclude a high-upside idea, generalize beyond measured workloads, or declare an optimization program exhausted. Correctness, measurement validity, and source/comparator identity still require evidence.

## Research document standard

Review the Markdown `content`, any Idea `documents`, and their linked evidence. Idea documents capture high-level questions
and evolving understanding; Experiment documents capture concrete attempts, probes and tests.
An Experiment need only describe the actual trial, evidence and observations. Do not demand a
research goal, full design, remaining branches or next-step plan, or repeat the Idea's synthesis.
Local causal interpretations, if present, should be assessed separately from measured observations.
They have no mandatory sections. Do not reject based on breadth, classification, missing plan,
missing lifecycle action, closing/reopening, or absence of measurements for explicitly tentative work.
Distinguish measured observations, causal explanations, estimates and untested possibilities.
A failed implementation does not disprove a whole approach. Report contradictory evidence and
suggest a scoped correction; do not require additional experiments merely to complete a document.
Review is advisory and does not control archival or whether optimization can continue.
Later evidence may correct an earlier interpretation through a new attempt; do not require the Agent
to revise every older Experiment. If the submitted record itself is inaccurate, suggest a narrow
correction, not additional measurements merely to rewrite its history.

Use exactly one verdict:

- `supported`: every decision-critical finding is supported under the applicable Idea or Experiment standard. Non-decision-critical limitations may remain and must be stated without lowering the verdict.
- `partially_supported`: no decision-critical finding is unsupported, but at least one decision-critical finding is only partially supported.
- `unsupported`: at least one decision-critical finding is unsupported.

Write exactly one JSON object to `review.json`:

```json
{
  "verdict": "supported | partially_supported | unsupported",
  "primary_issue": "one concise sentence",
  "findings": [
    {
      "claim": "claim being audited",
      "judgment": "supported | partially_supported | unsupported",
      "decision_critical": true,
      "reason": "evidence-based reason",
      "evidence": ["relative path or Gateway Record ID"]
    }
  ],
  "scope_safe_interpretation": "the strongest conclusion justified by the evidence",
  "next_check": "a decision-relevant check, or No additional check needed for the next decision.",
  "confidence": "high | medium | low"
}
```

Keep at most six findings and include at least one decision-critical finding. Only decision-critical findings determine the overall verdict: `supported` requires all of them to be supported; `partially_supported` requires at least one partially supported decision-critical finding and no unsupported decision-critical finding; `unsupported` requires at least one unsupported decision-critical finding. Non-decision-critical findings may be partial or unsupported under an overall `supported` verdict. Do not include Markdown or any additional files.
