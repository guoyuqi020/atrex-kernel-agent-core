"""Tests for concise experiment recording, prioritize-idea removal, false-negative guard,
and hardware-agnostic PROGRESS.md digest.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

from aka.contracts.runtime_tools import runtime_tools
from aka.experiment.measurement_store import MeasurementStore
from aka.resources.tools import sandbox as sandbox_cli
from aka.task.source.formats import Artifact
from aka.task.source.formats.source_tree import default_tree
from aka.workflow.light.host.errors import AgentRequestError
from aka.workflow.light.host.journal import SupervisorJournalService
from aka.workflow.light.host.progress_digest import (
    MAX_CONCISE_CONTENT_CHARS,
    MAX_CONCISE_TITLE_CHARS,
    MAX_DIGEST_BYTES,
    STAGNATION_PROBE_THRESHOLD,
    collect_wiki_coverage,
    render_progress_digest,
)
from aka.workflow.light.research.store import ResearchStore
from aka.workflow.light.support.paths import initialize_campaign_root

REPO_ROOT = Path(__file__).resolve().parents[1]
GPU_WIKI_ROOT = REPO_ROOT / "gpu-wiki"


def _make_service(
    tmp_path: Path,
    *,
    modules: tuple[str, ...] = ("ideas", "experiments"),
    platform: str | None = None,
    arch: str | None = None,
    with_wiki_symlink: bool = False,
) -> SupervisorJournalService:
    root = tmp_path / "campaign"
    policy, _ = default_tree({"kernel.py": b"def kernel(): return None\n"})
    initialize_campaign_root(
        root,
        name="concise-memory-test",
        launch_composition={
            "lock_version": 2,
            "profile": "test",
            "variables_digest": "test",
            "core_version": "test",
            "core_digest": "test",
            "tokens": [],
            "entries": [],
        },
        source={"file_system": "source_tree", "contract": policy},
    )
    if platform or arch:
        manifest_path = root / "campaign.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["runtime_configuration"] = {"platform": platform, "arch": arch, "dsl": "cuda"}
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    lineage = root / "lineages" / "t0001"
    workspace = lineage / "agent-workspace"
    workspace.mkdir(parents=True)
    (workspace / "kernel.py").write_text("def kernel(): return None\n", encoding="utf-8")
    if with_wiki_symlink and GPU_WIKI_ROOT.is_dir():
        (workspace / "gpu-wiki").symlink_to(GPU_WIKI_ROOT)
    subprocess.run(["git", "init", "-q"], cwd=workspace, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=workspace, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=workspace, check=True)
    subprocess.run(["git", "add", "kernel.py"], cwd=workspace, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=workspace, check=True)
    return SupervisorJournalService(
        workspace=workspace,
        campaign_root=lineage,
        evidence_root=lineage / "runtime-audit",
        research_root=lineage / "research",
        measurement_root=root / "measurements",
        tool_modules=modules,
        claim_review_enabled=False,
    )


def _record_dev_probe(service: SupervisorJournalService, idx: int) -> str:
    store = MeasurementStore(service.measurement_root)
    source = f"def kernel(): return {idx}\n".encode()
    commit = f"{idx:040x}"
    kernel = store.kernel(source, commit)
    with store.reserve(
        {
            "operation": "dev",
            "options": {"command": ["python3", "probe.py"]},
            "inputs": {"kernel.py": Artifact(source).digest},
            "trial": idx,
        },
        {"candidate": kernel},
        request_id=f"dev-{idx}",
    ) as task:
        rec = task.finish({"exit_code": 0, "stdout": f"probe {idx}\n", "stderr": ""}, cacheable=False)
    service.observe_measurement(rec["response"]["agent_result"])
    return rec["gateway_record_id"]


def _workspace_head_commit(service: SupervisorJournalService) -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=service.workspace,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _record_full_eval(
    service: SupervisorJournalService,
    idx: int,
    latency_us: float,
    *,
    correct: bool = True,
) -> str:
    store = MeasurementStore(service.measurement_root)
    source = f"def kernel(): return {idx}  # {latency_us}\n".encode()
    (service.workspace / "kernel.py").write_bytes(source)
    subprocess.run(["git", "add", "kernel.py"], cwd=service.workspace, check=True)
    subprocess.run(["git", "commit", "-qm", f"eval-{idx}"], cwd=service.workspace, check=True)
    commit = _workspace_head_commit(service)
    kernel = store.kernel(source, commit)
    sample = {
        "all_pass": correct,
        "correct": correct,
        "mode": "full",
        "latency_us_by_shape": {"0": latency_us},
        "latency_us_geomean": latency_us,
    }
    with store.reserve(
        {
            "operation": "evaluate",
            "options": {
                "command": ["python3", "test_kernel.py"],
                "evaluation_mode": "full",
                "evaluation_policy": {"mode": "full"},
            },
            "inputs": {"kernel.py": Artifact(source).digest},
            "kernel_ids": {"candidate": commit},
            "trial": idx,
        },
        {"candidate": kernel},
        request_id=f"eval-{idx}",
    ) as task:
        rec = task.finish(
            {
                "exit_code": 0,
                "stdout": json.dumps(sample) + "\n",
                "stderr": "",
            },
            cacheable=True,
        )
    service.observe_measurement(rec["response"]["agent_result"])
    return rec["gateway_record_id"]


def test_prioritize_idea_removed_from_surface_while_store_replays_history(tmp_path):
    tools = runtime_tools(
        ("env", "evaluate"),
        research_modules=("ideas", "experiments"),
        submissions=True,
        wiki=False,
    )
    assert "prioritize-idea" not in tools
    assert "record-idea" in tools
    assert "record-experiment" in tools
    assert not hasattr(ResearchStore, "prioritize")

    # CLI rejects --kind prioritize-idea
    res = subprocess.run(
        [sys.executable, str(REPO_ROOT / "src/aka/resources/tools/sandbox.py"), "--kind", "prioritize-idea"],
        capture_output=True,
        text=True,
    )
    assert res.returncode != 0

    # Host rejects idea_prioritize
    service = _make_service(tmp_path)
    with pytest.raises(ValueError, match="unsupported Runtime research/report operation"):
        service.execute({"operation": "idea_prioritize", "request": {"idea_ids": []}})

    # ResearchStore still replays legacy idea.reordered events read-only without error
    store = ResearchStore(tmp_path / "legacy-research")
    store.observe_idea({"idea_id": "idea_a", "revision": 1, "name": "A", "status": "open"})
    store.observe_idea({"idea_id": "idea_b", "revision": 1, "name": "B", "status": "open"})
    store.append("idea.reordered", {"idea_id": "idea_b", "before_idea_id": "idea_a"}, origin={"trajectory": 1})
    state = store.read()
    assert state["queue"] == ["idea_b", "idea_a"]


def test_inline_concise_record_cli_and_length_caps(tmp_path):
    payload = sandbox_cli.journal_request(
        "record-experiment",
        [
            "--kind", "record-experiment",
            "--category", "milestone",
            "--title", "Vectorized SMEM loader",
            "--change", "128-bit coalesced load",
            "--result", "Full Eval 310 us (-18%)",
            "--next", "Test double buffering",
            "--wiki-query-id", "wq_abc123",
            "--gateway-record-id", "gateway-" + "1" * 32,
        ],
    )
    req = payload["request"]
    assert req["name"] == "Vectorized SMEM loader"
    assert req["category"] == "milestone"
    assert req["wiki_query_ids"] == ["wq_abc123"]
    assert "Change: 128-bit coalesced load" in req["content"]
    assert "Result: Full Eval 310 us (-18%)" in req["content"]
    assert "Next: Test double buffering" in req["content"]
    assert len(req["content"]) <= MAX_CONCISE_CONTENT_CHARS

    # Oversized inline content rejected cleanly by CLI
    with pytest.raises(SystemExit) as exc_cli:
        sandbox_cli.journal_request(
            "record-experiment",
            [
                "--kind", "record-experiment",
                "--category", "architecture",
                "--title", "Too long",
                "--summary", "x" * (MAX_CONCISE_CONTENT_CHARS + 10),
            ],
        )
    assert exc_cli.value.code == 2

    # Host also enforces both title and content length caps
    service = _make_service(tmp_path)
    with pytest.raises(AgentRequestError) as exc_len:
        service.execute({
            "operation": "experiment_record",
            "request": {"name": "Long body", "content": "a" * (MAX_CONCISE_CONTENT_CHARS + 1)},
        })
    assert exc_len.value.response["error"]["code"] == "record_too_long"

    with pytest.raises(AgentRequestError) as exc_title:
        service.execute({
            "operation": "experiment_record",
            "request": {"name": "t" * (MAX_CONCISE_TITLE_CHARS + 1), "content": "Short body."},
        })
    assert exc_title.value.response["error"]["code"] == "title_too_long"


def test_unimproved_record_budget_cap_revision_and_fe_reset(tmp_path):
    service = _make_service(tmp_path, modules=("experiments",))
    g1 = _record_dev_probe(service, 1)
    first_id = None
    for idx in range(3):
        res = service.execute({
            "operation": "experiment_record",
            "request": {
                "category": "architecture",
                "name": f"Attempt {idx + 1}",
                "content": f"Tried layout variant {idx + 1}.",
                "gateway_record_ids": [g1],
            },
        })
        assert res["status"] == "recorded"
        if first_id is None:
            first_id = res["experiment_id"]

    # 4th new unimproved record is blocked with record_budget_reached
    with pytest.raises(AgentRequestError) as exc_cap:
        service.execute({
            "operation": "experiment_record",
            "request": {
                "category": "architecture",
                "name": "Attempt 4 should fail",
                "content": "Another micro probe.",
                "gateway_record_ids": [g1],
            },
        })
    assert exc_cap.value.response["error"]["code"] == "record_budget_reached"

    # Revising an existing record in place with --id still works
    revised = service.execute({
        "operation": "experiment_record",
        "request": {
            "experiment_id": first_id,
            "content": "Consolidated attempt 1 + 4 findings.",
        },
    })
    assert revised["status"] == "updated"
    assert revised["revision"] == 2

    # A passing Full-Evaluate improvement resets the unimproved record counter
    time.sleep(0.02)
    fe1 = _record_full_eval(service, 10, 320.0, correct=True)
    ms = service.execute({
        "operation": "experiment_record",
        "request": {
            "category": "milestone",
            "name": "Baseline FE 320 us",
            "content": "Full Eval passed at 320 us.",
            "gateway_record_ids": [fe1],
        },
    })
    assert ms["status"] == "recorded"

    # New record after the FE improvement is allowed again
    after_fe = service.execute({
        "operation": "experiment_record",
        "request": {
            "category": "architecture",
            "name": "Post-FE next step",
            "content": "Testing next pipeline stage after FE jump.",
        },
    })
    assert after_fe["status"] == "recorded"


def test_falsification_neg_scope_guard_downgrades_unverified_capability_claims(tmp_path):
    service = _make_service(tmp_path, modules=("experiments",), with_wiki_symlink=True)
    gw_id = _record_dev_probe(service, 1)

    # 1. falsification defaults to attempt_only
    default_rec = service.execute({
        "operation": "experiment_record",
        "request": {
            "category": "falsification",
            "name": "Padded tile regressed",
            "content": "Padding dropped active blocks.",
            "gateway_record_ids": [gw_id],
        },
    })
    assert default_rec["neg_scope"] == "attempt_only"
    assert not default_rec.get("neg_scope_downgraded")

    # 2. capability_absent without verified wiki_query_id is auto-downgraded to attempt_only
    downgraded = service.execute({
        "operation": "experiment_record",
        "request": {
            "category": "falsification",
            "neg_scope": "capability_absent",
            "name": "Claimed async bulk copy unsupported",
            "content": "Compiler rejected bare intrinsic.",
            "gateway_record_ids": [gw_id],
            "wiki_query_ids": ["wq_fake_not_in_results"],
        },
    })
    assert downgraded["neg_scope"] == "attempt_only"
    assert downgraded["neg_scope_downgraded"] is True
    assert "ATTEMPT_ONLY" in downgraded["advisory"]

    # 3. capability_absent WITH both real gateway_record_id and archived wiki_query_id succeeds
    wiki_results = service.campaign_root.parent / "wiki" / "results"
    wiki_results.mkdir(parents=True, exist_ok=True)
    (wiki_results / "wq_real_001.json").write_text(
        json.dumps({"query_id": "wq_real_001", "results": []}),
        encoding="utf-8",
    )
    verified = service.execute({
        "operation": "experiment_record",
        "request": {
            "category": "falsification",
            "neg_scope": "capability_absent",
            "name": "Verified unsupported instruction",
            "content": "Checked Wiki alias and confirmed unsupported.",
            "gateway_record_ids": [gw_id],
            "wiki_query_ids": ["wq_real_001"],
        },
    })
    assert verified["neg_scope"] == "capability_absent"
    assert not verified.get("neg_scope_downgraded")


def test_experiment_recording_hint_suppresses_routine_dev_and_fires_pivot_check(tmp_path):
    service = _make_service(tmp_path, modules=("experiments",))
    # First 11 routine dev probes produce no recording hint
    last_dev = None
    for idx in range(1, STAGNATION_PROBE_THRESHOLD):
        last_dev = _record_dev_probe(service, idx)
        assert service.experiment_recording_hint({"gateway_record_id": last_dev}) is None

    # Full evaluate returns concise record-experiment hint
    fe_id = _record_full_eval(service, 50, 400.0, correct=True)
    fe_hint = service.experiment_recording_hint({"gateway_record_id": fe_id})
    assert fe_hint is not None
    assert fe_hint["operation"] == "record-experiment"
    assert "<= 600 chars" in fe_hint["instruction"]

    # After 12 probes without a newer FE improvement, dev probe emits hardware-agnostic PIVOT CHECK
    time.sleep(0.02)
    for idx in range(100, 100 + STAGNATION_PROBE_THRESHOLD):
        last_dev = _record_dev_probe(service, idx)
    pivot_hint = service.experiment_recording_hint({"gateway_record_id": last_dev})
    assert pivot_hint is not None
    assert pivot_hint["operation"] == "pivot-check"
    assert "[PIVOT CHECK]" in pivot_hint["instruction"]
    for forbidden in ("PPU", "ZW-M890P", "NVIDIA", "Blackwell", "Hopper"):
        assert forbidden.casefold() not in pivot_hint["instruction"].casefold()


@pytest.mark.skipif(not GPU_WIKI_ROOT.is_dir(), reason="gpu-wiki directory not present")
def test_hardware_agnostic_wiki_coverage_zwm890p_and_blackwell(tmp_path):
    # 1. ZW-M890P target: extracts PPU-native instructions dynamically from hardware_wiki
    ws_ppu = tmp_path / "ws_ppu"
    ws_ppu.mkdir()
    (ws_ppu / "kernel.py").write_text(
        "// uses ppu.ldmatrix.swzl for shared memory load\n", encoding="utf-8"
    )
    camp_ppu = tmp_path / "camp_ppu"
    camp_ppu.mkdir()
    (camp_ppu / "campaign.json").write_text(
        json.dumps({"settings": {"platform": "ZW-M890P", "arch": "sm_89", "dsl": "cuda"}}),
        encoding="utf-8",
    )
    cov_ppu = collect_wiki_coverage(ws_ppu, camp_ppu, None, wiki_root=GPU_WIKI_ROOT)
    assert cov_ppu["target"]["vendor"] == "ppu"
    assert cov_ppu["target"]["arch"] == "zwm890p"
    assert "ppu.ldmatrix.swzl" in cov_ppu["observed_primitives"]
    assert "ppu.cp.async.aiu.bulk.tensor" in cov_ppu["absent_primitives"]
    assert "ppu.mma.sync.aligned.m16n16k32" in cov_ppu["absent_primitives"]
    assert any(d["id"].startswith("ppu.") for d in cov_ppu["kernel_wiki_docs"])

    # 2. NVIDIA B200 target: extracts Blackwell instructions dynamically from the exact same code
    ws_nv = tmp_path / "ws_nv"
    ws_nv.mkdir()
    (ws_nv / "kernel.py").write_text("// baseline scalar kernel\n", encoding="utf-8")
    camp_nv = tmp_path / "camp_nv"
    camp_nv.mkdir()
    (camp_nv / "campaign.json").write_text(
        json.dumps({"settings": {"platform": "B200", "arch": "sm_100a", "dsl": "cuda"}}),
        encoding="utf-8",
    )
    cov_nv = collect_wiki_coverage(ws_nv, camp_nv, None, wiki_root=GPU_WIKI_ROOT)
    assert cov_nv["target"]["vendor"] == "nvidia"
    assert cov_nv["target"]["arch"] == "blackwell"
    assert len(cov_nv["absent_primitives"]) > 0
    assert not any("ppu." in p for p in cov_nv["absent_primitives"])


@pytest.mark.skipif(not GPU_WIKI_ROOT.is_dir(), reason="gpu-wiki directory not present")
def test_progress_md_projects_bounded_factual_digest(tmp_path):
    service = _make_service(
        tmp_path,
        modules=("experiments",),
        platform="ZW-M890P",
        arch="sm_89",
        with_wiki_symlink=True,
    )
    fe1 = _record_full_eval(service, 1, 500.0, correct=True)
    time.sleep(0.02)
    fe2 = _record_full_eval(service, 2, 350.0, correct=True)
    service.execute({
        "operation": "experiment_record",
        "request": {
            "category": "milestone",
            "name": "Coalesced vectorized load",
            "content": "Full Eval dropped from 500 us to 350 us.",
            "gateway_record_ids": [fe2],
        },
    })
    service.execute({
        "operation": "experiment_record",
        "request": {
            "category": "falsification",
            "neg_scope": "capability_absent",
            "name": "Unverified TMA claim",
            "content": "Bare TMA macro failed to compile.",
            "gateway_record_ids": [fe1],
        },
    })
    service.publish_research_files()
    progress = (service.workspace / "PROGRESS.md").read_text(encoding="utf-8")
    assert "## Verified frontier jumps" in progress
    assert "500.00 us (base)" in progress
    assert "350.00 us (-30.0%)" in progress
    assert "## Key findings" in progress
    assert "[falsification][ATTEMPT_ONLY]" in progress
    assert "## Target-hardware Wiki coverage & stagnation" in progress
    assert "ppu.cp.async.aiu.bulk.tensor" in progress

    # Digest renderer itself enforces MAX_DIGEST_BYTES hard cap
    huge_digest = {
        "jumps": [
            {
                "kernel_commit_id": f"{i:040x}",
                "latency_us_geomean": 100.0 - i,
                "delta_pct": -5.0,
                "gateway_record_id": f"gateway-{i:032x}",
                "note": "Long jump description " * 5,
            }
            for i in range(10)
        ],
        "key_findings": [
            {
                "category": "architecture",
                "name": f"Finding {i} " + ("detail " * 15),
                "gateway_record_id": f"gateway-{i:032x}",
            }
            for i in range(20)
        ],
        "dev_since_fe_improve": 15,
        "eval_since_fe_improve": 2,
        "probes_since_fe_improve": 17,
        "records_since_fe_improve": 3,
        "max_unimproved_records": 3,
    }
    rendered = "\n".join(render_progress_digest(huge_digest))
    assert len(rendered.encode("utf-8")) <= MAX_DIGEST_BYTES


def test_inline_record_idea_cli_without_scratch_directory():
    payload = sandbox_cli.journal_request(
        "record-idea",
        [
            "--kind", "record-idea",
            "--title", "Async tensor pipeline",
            "--summary", "Overlap global loads with MMA using hardware async bulk copy",
            "--next", "Dispatch idea-executor to prototype single-stage pipeline",
        ],
    )
    assert payload["operation"] == "idea_update"
    req = payload["request"]
    assert req["name"] == "Async tensor pipeline"
    assert "Overlap global loads" in req["content"]
    assert "Next: Dispatch idea-executor" in req["content"]


@pytest.mark.parametrize("modules", [(), ("ideas",), ("experiments",), ("ideas", "experiments")])
def test_idea_executor_agent_installed_only_for_both_mode(tmp_path, modules):
    from types import SimpleNamespace
    from aka.task.candidate_workspace.content import install_files
    from aka.workflow.light.runtime_resources import install_runtime_resources

    workspace = tmp_path / "ws"
    workspace.mkdir()
    campaign_root = tmp_path / "campaign"
    campaign_root.mkdir()
    campaign = SimpleNamespace(
        research_modules=modules,
        candidate_workspace=SimpleNamespace(install_files=install_files),
        problem=SimpleNamespace(agent=SimpleNamespace(files=())),
        problem_provider=SimpleNamespace(runtime_files=lambda _p: ()),
        _module_resources=SimpleNamespace(install=lambda _ws: None),
        agent_reference_paths=(),
        campaign_root=campaign_root,
    )
    install_runtime_resources(campaign, workspace)
    agent_file = workspace / ".claude" / "agents" / "idea-executor.md"
    assert agent_file.is_file() == (set(modules) == {"ideas", "experiments"})
    if agent_file.is_file():
        text = agent_file.read_text(encoding="utf-8")
        assert "name: idea-executor" in text
        assert "--idea-id" in text
        assert "Do NOT call `--kind record-idea`" in text
        assert "Do NOT call `--kind submit-kernel`" in text
        for forbidden in ("PPU", "ZW-M890P", "NVIDIA", "Blackwell", "Hopper"):
            assert forbidden.casefold() not in text.casefold()


def test_small_fe_tweak_does_not_reset_stagnation_while_5pct_jump_does(tmp_path):
    service = _make_service(tmp_path, modules=("experiments",))
    fe0 = _record_full_eval(service, 1, 500.0, correct=True)
    time.sleep(0.02)
    for idx in range(3):
        service.execute({
            "operation": "experiment_record",
            "request": {
                "category": "architecture",
                "name": f"Local tweak {idx + 1}",
                "content": f"Small parameter tweak {idx + 1}.",
                "gateway_record_ids": [fe0],
            },
        })

    # Tiny 2% FE improvement (500 -> 490) must NOT reset the 3-record stagnation budget
    time.sleep(0.02)
    fe_tiny = _record_full_eval(service, 2, 490.0, correct=True)
    with pytest.raises(AgentRequestError) as exc_cap:
        service.execute({
            "operation": "experiment_record",
            "request": {
                "category": "architecture",
                "name": "Another tweak after tiny 2% FE",
                "content": "Should still hit record budget.",
                "gateway_record_ids": [fe_tiny],
            },
        })
    assert exc_cap.value.response["error"]["code"] == "record_budget_reached"

    # Substantial >= 5% FE improvement (500 -> 440, -12%) DOES reset the budget
    time.sleep(0.02)
    fe_big = _record_full_eval(service, 3, 440.0, correct=True)
    res = service.execute({
        "operation": "experiment_record",
        "request": {
            "category": "architecture",
            "name": "Next structural step after 12% FE jump",
            "content": "Allowed because substantial FE jump reset budget.",
            "gateway_record_ids": [fe_big],
        },
    })
    assert res["status"] == "recorded"


def test_sandbox_cli_detects_explicit_and_cwd_worktree(tmp_path, monkeypatch):
    main_ws = tmp_path / "agent-workspace"
    wt_a = main_ws / "scratch" / "worktrees" / "idea_a"
    wt_sub = wt_a / "impl"
    wt_sub.mkdir(parents=True)

    assert sandbox_cli._detect_worktree(main_ws, "./scratch/worktrees/idea_a/") == "scratch/worktrees/idea_a"
    monkeypatch.chdir(main_ws)
    assert sandbox_cli._detect_worktree(main_ws, None) is None
    monkeypatch.chdir(wt_sub)
    assert sandbox_cli._detect_worktree(main_ws, None) == "scratch/worktrees/idea_a"


def test_worktree_snapshot_overlay_and_concurrent_git_commits(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from types import SimpleNamespace
    from aka.task.candidate_workspace.agent_git import AgentGit, DirtyKernelWorktree
    from aka.workflow.light.host.workspace import snapshot, snapshot_worktree_overlay
    from aka.workflow.light.orchestration.supervisor_runtime import SupervisorRuntime

    main_ws = tmp_path / "agent-workspace"
    main_ws.mkdir()
    (main_ws / "kernel.py").write_text("def kernel(): return 'V0'\n", encoding="utf-8")
    (main_ws / "reference.py").write_text("def ref(): return 'REF'\n", encoding="utf-8")
    (main_ws / "shapes.json").write_text('{"0": [16, 16]}\n', encoding="utf-8")
    git_main = AgentGit(main_ws)
    git_main.prepare()
    v0_commit = git_main.head()
    assert v0_commit is not None

    # Create two concurrent isolated worktrees under scratch/worktrees/
    wt_a = main_ws / "scratch" / "worktrees" / "idea_a"
    wt_b = main_ws / "scratch" / "worktrees" / "idea_b"
    (main_ws / "scratch" / "worktrees").mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "-C", str(main_ws), "worktree", "add", "-b", "wt/idea_a", str(wt_a), "HEAD"], check=True)
    subprocess.run(["git", "-C", str(main_ws), "worktree", "add", "-b", "wt/idea_b", str(wt_b), "HEAD"], check=True)

    # Validate SupervisorRuntime._resolve_worktree security checks
    cap = SimpleNamespace(workspace=main_ws)
    rt = object.__new__(SupervisorRuntime)
    assert rt._resolve_worktree(cap, "scratch/worktrees/idea_a") == wt_a.resolve()
    assert rt._resolve_worktree(cap, "scratch/worktrees/idea_b") == wt_b.resolve()
    assert rt._resolve_worktree(cap, None) is None

    for bad in ("../escape", "scratch/other/idea_a", "scratch/worktrees/..bad", "scratch/worktrees/missing"):
        with pytest.raises(AgentRequestError) as exc_bad:
            rt._resolve_worktree(cap, bad)
        assert exc_bad.value.response["error"]["code"] == "invalid_worktree"

    # Foreign git repo placed under scratch/worktrees/foreign must be rejected
    foreign = main_ws / "scratch" / "worktrees" / "foreign"
    foreign.mkdir()
    subprocess.run(["git", "-C", str(foreign), "init", "-q"], check=True)
    with pytest.raises(AgentRequestError) as exc_foreign:
        rt._resolve_worktree(cap, "scratch/worktrees/foreign")
    assert exc_foreign.value.response["error"]["code"] == "invalid_worktree"

    # Concurrent edits + commits + snapshots in wt_a and wt_b
    def run_slot(wt: Path, tag: str) -> tuple[str, str]:
        (wt / "kernel.py").write_text(f"def kernel(): return '{tag}'\n", encoding="utf-8")
        (wt / "scratch").mkdir(exist_ok=True)
        (wt / "scratch" / f"probe_{tag}.py").write_text(f"print('{tag}')\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(wt), "add", "kernel.py"], check=True)
        subprocess.run(["git", "-C", str(wt), "commit", "-qm", f"impl {tag}"], check=True)
        staged = tmp_path / f"staged_{tag}"
        staged.mkdir()
        snapshot_worktree_overlay(main_ws, wt, staged)
        assert (staged / "reference.py").read_text(encoding="utf-8") == "def ref(): return 'REF'\n"
        assert (staged / "shapes.json").is_file()
        assert (staged / "kernel.py").read_text(encoding="utf-8") == f"def kernel(): return '{tag}'\n"
        assert (staged / "scratch" / f"probe_{tag}.py").is_file()
        commit = AgentGit(wt).kernel_commit()
        return commit, (staged / "kernel.py").read_text(encoding="utf-8")

    with ThreadPoolExecutor(max_workers=2) as pool:
        fa = pool.submit(run_slot, wt_a, "A")
        fb = pool.submit(run_slot, wt_b, "B")
        commit_a, src_a = fa.result()
        commit_b, src_b = fb.result()

    assert commit_a != commit_b
    assert commit_a != v0_commit and commit_b != v0_commit
    assert "'A'" in src_a and "'B'" in src_b
    # Both commits are immediately reachable from main workspace's Git repo (ready for submit-kernel)
    assert git_main.commit_reachable(commit_a)
    assert git_main.commit_reachable(commit_b)
    # Main workspace remains completely clean and its snapshot excludes scratch/worktrees/
    assert git_main.kernel_commit() == v0_commit
    staged_main = tmp_path / "staged_main"
    staged_main.mkdir()
    snapshot(main_ws, staged_main)
    assert not (staged_main / "scratch" / "worktrees").exists()
    assert (staged_main / "kernel.py").read_text(encoding="utf-8") == "def kernel(): return 'V0'\n"

    # Dirty file in wt_a only blocks wt_a, never wt_b
    (wt_a / "kernel.py").write_text("def kernel(): return 'DIRTY'\n", encoding="utf-8")
    with pytest.raises(DirtyKernelWorktree):
        AgentGit(wt_a).kernel_commit()
    assert AgentGit(wt_b).kernel_commit() == commit_b
    # Retained worktrees stay intact on disk
    assert wt_a.is_dir() and wt_b.is_dir()


def test_candidate_archive_selects_top_specialist_and_diverse_commits_with_dag_and_worktree(tmp_path):
    from aka.workflow.light.host.progress_digest import build_candidate_archive

    service = _make_service(
        tmp_path,
        modules=("ideas", "experiments"),
        platform="ZW-M890P",
        arch="sm_89",
        with_wiki_symlink=True,
    )
    ws = service.workspace
    store = MeasurementStore(service.measurement_root)

    def _eval_commit(tag: str, code: str, by_shape: dict[str, float], target_dir: Path | None = None) -> tuple[str, str]:
        d = target_dir or ws
        (d / "kernel.py").write_text(code, encoding="utf-8")
        subprocess.run(["git", "-C", str(d), "add", "kernel.py"], check=True)
        subprocess.run(["git", "-C", str(d), "commit", "-qm", tag], check=True)
        commit = subprocess.run(
            ["git", "-C", str(d), "rev-parse", "HEAD"],
            check=True, capture_output=True, text=True,
        ).stdout.strip()
        src = code.encode("utf-8")
        kernel = store.kernel(src, commit)
        vals = list(by_shape.values())
        gm = 1.0
        for v in vals:
            gm *= v
        gm = gm ** (1.0 / len(vals))
        sample = {
            "all_pass": True,
            "correct": True,
            "mode": "full",
            "latency_us_by_shape": by_shape,
            "latency_us_geomean": gm,
        }
        with store.reserve(
            {
                "operation": "evaluate",
                "options": {
                    "command": ["python3", "test_kernel.py"],
                    "evaluation_mode": "full",
                    "evaluation_policy": {"mode": "full"},
                },
                "inputs": {"kernel.py": Artifact(src).digest},
                "kernel_ids": {"candidate": commit},
                "tag": tag,
            },
            {"candidate": kernel},
            request_id=f"arch-{tag}",
        ) as task:
            rec = task.finish({"exit_code": 0, "stdout": json.dumps(sample) + "\n", "stderr": ""}, cacheable=True)
        service.observe_measurement(rec["response"]["agent_result"], update_working_head=(target_dir is None))
        return commit, rec["gateway_record_id"]

    # Base commit (will have multiple children)
    c_base, r_base = _eval_commit("base", "// baseline\ndef kernel(): pass\n", {"0": 600.0, "1": 600.0})
    # Global top #1 (wins shape 0)
    c_top1, r_top1 = _eval_commit(
        "top1",
        "// ppu.mma.sync.aligned.m16n16k32\ndef kernel(): return 1\n",
        {"0": 200.0, "1": 312.5},
    )
    # Global top #2 (child of top1)
    c_top2, r_top2 = _eval_commit(
        "top2",
        "// ppu.mma.sync.aligned.m16n16k32 v2\ndef kernel(): return 2\n",
        {"0": 250.0, "1": 313.6},
    )
    # Branch from base into retained worktrees for specialist + arch_diverse
    wt_spec = ws / "scratch" / "worktrees" / "spec_small"
    wt_div = ws / "scratch" / "worktrees" / "aiu_v1"
    (ws / "scratch" / "worktrees").mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "-C", str(ws), "worktree", "add", "-b", "wt/spec", str(wt_spec), c_base], check=True)
    subprocess.run(["git", "-C", str(ws), "worktree", "add", "-b", "wt/aiu", str(wt_div), c_base], check=True)

    # Slower global GeoMean (~350 us) but dominates shape 1 (122.5 us vs 312.5 us)
    c_spec, r_spec = _eval_commit(
        "spec",
        "// shape-1 specialist\ndef kernel(): return 3\n",
        {"0": 1000.0, "1": 122.5},
        target_dir=wt_spec,
    )
    # Slower global GeoMean (420 us) but uses novel high-upside primitives
    c_div, r_div = _eval_commit(
        "div",
        "// ppu.cp.async.aiu.bulk.tensor + ppu.ldmatrix.swzl\ndef kernel(): return 4\n",
        {"0": 420.0, "1": 420.0},
        target_dir=wt_div,
    )

    archive = build_candidate_archive(
        store,
        {r_base, r_top1, r_top2, r_spec, r_div},
        ws,
        target_primitives=[
            "ppu.mma.sync.aligned.m16n16k32",
            "ppu.cp.async.aiu.bulk.tensor",
            "ppu.ldmatrix.swzl",
        ],
    )
    by_commit = {row["kernel_commit_id"]: row for row in archive}
    assert by_commit[c_top1]["role"] == "top_geomean"
    assert by_commit[c_top1]["children"] >= 1
    assert by_commit[c_top2]["role"] == "top_geomean"
    assert by_commit[c_spec]["role"] == "shape_specialist"
    assert by_commit[c_spec]["pareto_shape_wins"] == 1
    assert by_commit[c_spec]["children"] == 0
    assert by_commit[c_spec]["worktree"] == "scratch/worktrees/spec_small"
    assert by_commit[c_div]["role"] == "arch_diverse"
    assert by_commit[c_div]["children"] == 0
    assert by_commit[c_div]["worktree"] == "scratch/worktrees/aiu_v1"
    assert "ppu.cp.async.aiu.bulk.tensor" in by_commit[c_div]["primitives"]
    assert "ppu.ldmatrix.swzl" in by_commit[c_div]["primitives"]

    # Verify PROGRESS.md renders the archive cleanly
    service.publish_research_files()
    progress = (ws / "PROGRESS.md").read_text(encoding="utf-8")
    assert "## Candidate archive (branchable historical commits)" in progress
    assert "[top_geomean]" in progress
    assert "[shape_specialist]" in progress
    assert "[arch_diverse]" in progress
    assert "wt: `scratch/worktrees/aiu_v1`" in progress
    assert "children=0" in progress



