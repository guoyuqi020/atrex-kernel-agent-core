---
name: command
description: Run a custom GPU probe or test from the engineering workspace and inspect its output and artifacts.
---

# Command

Read `.agents/skills/gpu-measurement/references/common.md` before the first GPU call.
Use this operation’s `--help` for current options and defaults; examples are not a complete schema.

```bash
python3 tools/sandbox.py --kind command -- python3 -m scratch.probe
```

Uploads the engineering workspace, including candidate, scratch and safe tools, and synchronizes
scratch artifacts back. Git internals, control files, Skills and bulk records are excluded.
Use module form for Python scripts so the workspace root stays importable. Custom code may compile,
profile or test hypotheses, but does not replace official evaluation. Packages, processes and other
remote state are not retained between calls.
The receipt includes complete stdout, stderr and the exit code, including failed commands.

Commands start at the uploaded workspace root. Prefer `python3 -m scratch.probe` to running
`scratch/probe.py` directly: the latter puts scratch, not the workspace root, at `sys.path[0]`.
A probe’s own relative file accesses still follow its cwd. Inspect `result.stdout`, `result.stderr`
and `result.exit_code` before interpreting its findings. Use Help for additional inputs and artifact
synchronization options; only returned files survive remote execution.

Read `.agents/skills/gpu-measurement/references/records.md` for Record lookup and Git source identities.
