# Other enabled Runtime tools

Read [shared rules](common.md) before execution and use each operation’s Help for its current schema.

## env

```bash
python3 tools/sandbox.py --kind env
```

Observes the remote target, not the local Agent host. Hardware defaults to the Campaign selection.
`declarations.operations` lists this Campaign's enabled Runtime `--kind` names, matching Help.
The complete redacted capability result is returned and archived, without becoming correctness
evidence. Its task_worker_requirements identifies Task dependency pins; match these when selecting
imports and APIs. Read this tool's help for optional capability queries.

## profile

```bash
python3 tools/sandbox.py --kind profile --help
python3 tools/sandbox.py --kind profile
```

Profiles the current Kernel with managed inputs. Use this tool's help for supported profilers,
levels, counters and Shape selection. Counters and profiler classifications are diagnostic clues,
not correctness evidence or proof of a causal mechanism.

## dev

```bash
python3 tools/sandbox.py --kind dev -- python3 -c 'print("probe")'
```

Runs self-contained probes without uploading the candidate workspace automatically. Declare every
extra workspace input with --input and returned files with --sync. This is diagnostic evidence;
remote state is not retained between calls.
The receipt includes complete stdout, stderr and the exit code, including failed probes.

## check

```bash
python3 tools/sandbox.py --kind check --help
python3 tools/sandbox.py --kind check
```

Requests compilation diagnostics for the current Kernel. A successful check does not establish
full workload correctness or performance, and may not exercise kernels compiled on first launch.

## disassemble

```bash
python3 tools/sandbox.py --kind disassemble --help
python3 tools/sandbox.py --kind disassemble
```

Requests assembly diagnostics for the current Kernel. Query this tool's help for supported output
formats. Assembly is diagnostic evidence, not a correctness or performance measurement.
