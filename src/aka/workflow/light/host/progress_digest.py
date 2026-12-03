"""Deterministic, hardware-agnostic research digest and stagnation guard for Light.

All logic here is pure Python over MeasurementStore records, ResearchStore state,
and the mounted gpu-wiki indexes (when present). No hardware names are hardcoded
and no LLM calls are performed.
"""
from __future__ import annotations

import importlib.util
import json
import math
import re
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping, Sequence

EXPERIMENT_CATEGORIES = frozenset({"architecture", "milestone", "falsification"})
EXPERIMENT_NEG_SCOPES = frozenset({"attempt_only", "capability_absent"})

MAX_CONCISE_TITLE_CHARS = 120
MAX_CONCISE_CONTENT_CHARS = 600
MAX_UNIMPROVED_RECORDS = 3
STAGNATION_PROBE_THRESHOLD = 12
MIN_SUBSTANTIAL_IMPROVE_RATIO = 0.05
MAX_DIGEST_BYTES = 2400

_CATEGORY_PRIORITY = {"architecture": 0, "falsification": 1, "milestone": 2}


def _parse_iso(value: object) -> float | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _finite_pos(value: object) -> float | None:
    if type(value) in {int, float} and math.isfinite(float(value)) and float(value) > 0:
        return float(value)
    return None


def _extract_agent_view(record: Mapping[str, object]) -> Mapping[str, object]:
    """Return the canonical agent_result view from a sealed MeasurementStore record or raw dict."""
    resp = record.get("response")
    if isinstance(resp, Mapping):
        ar = resp.get("agent_result")
        if isinstance(ar, Mapping):
            return ar
    return record


def _record_commit_id(record: Mapping[str, object]) -> str:
    view = _extract_agent_view(record)
    for src in (view, record):
        cid = src.get("kernel_commit_id")
        if isinstance(cid, str) and cid:
            return cid
    kernels = record.get("kernels")
    if isinstance(kernels, Mapping):
        cand = kernels.get("candidate")
        if isinstance(cand, Mapping):
            cid = cand.get("kernel_id") or cand.get("kernel_commit_id")
            if isinstance(cid, str) and cid:
                return cid
    return ""


def _full_eval_geomean_us(record: Mapping[str, object]) -> float | None:
    if record.get("operation") != "evaluate":
        return None
    # Fast path: use AKA's canonical standard_full_evaluation parser when available
    try:
        from aka.experiment.frontier import standard_full_evaluation
        parsed = standard_full_evaluation(dict(record))
        if isinstance(parsed, Mapping) and parsed.get("passed") is True:
            gm = _finite_pos(parsed.get("latency_us_geomean"))
            if gm is not None:
                return gm
    except Exception:
        pass

    view = _extract_agent_view(record)
    if view.get("operation", record.get("operation")) != "evaluate":
        return None
    if view.get("status") != "completed":
        return None
    result = view.get("result")
    if not isinstance(result, Mapping):
        return None
    if result.get("correct") is not True and result.get("all_pass") is not True:
        return None
    mode = result.get("mode")
    if mode not in {None, "full"}:
        return None
    scope = view.get("scope") or record.get("scope")
    if isinstance(scope, Mapping):
        smode = scope.get("mode")
        if smode not in {None, "full"}:
            return None
    summary = result.get("summary")
    if isinstance(summary, Mapping):
        gm = _finite_pos(summary.get("latency_us_geomean") or summary.get("geomean_us"))
        if gm is not None:
            return gm
    gm = _finite_pos(result.get("latency_us_geomean") or view.get("latency_us_geomean"))
    if gm is not None:
        return gm
    by_shape = result.get("latency_us_by_shape")
    if isinstance(by_shape, Mapping) and by_shape:
        vals = [_finite_pos(v) for v in by_shape.values()]
        vals = [v for v in vals if v is not None]
        if vals:
            return math.exp(sum(math.log(v) for v in vals) / len(vals))
    per_shape = result.get("per_shape") or result.get("shapes")
    if isinstance(per_shape, Mapping) and per_shape:
        vals = []
        for item in per_shape.values():
            if isinstance(item, Mapping):
                v = _finite_pos(item.get("latency_us") or item.get("median_us") or item.get("mean_us"))
                if v is not None:
                    vals.append(v)
        if vals:
            return math.exp(sum(math.log(v) for v in vals) / len(vals))
    return None


def _record_timestamp(record: Mapping[str, object]) -> float | None:
    for key in ("created_at", "completed_at", "started_at", "recorded_at", "updated_at"):
        ts = _parse_iso(record.get(key))
        if ts is not None:
            return ts
    return None


def analyze_frontier_and_stagnation(
    store: Any,
    visible_record_ids: Sequence[str] | set[str],
    experiments: Sequence[Mapping[str, object]],
) -> dict[str, Any]:
    """Extract verified Full-Evaluate frontier jumps and probe/record stagnation counts."""
    records: list[tuple[float, str, Mapping[str, object]]] = []
    passing_fe_ids: set[str] = set()
    passing_fe_rows: list[tuple[float, str, str, float]] = []

    for idx, rid in enumerate(sorted(visible_record_ids)):
        try:
            rec = store.read(rid)
        except Exception:
            continue
        if not isinstance(rec, Mapping):
            continue
        ts = _record_timestamp(rec)
        sort_key = ts if ts is not None else float(idx)
        records.append((sort_key, rid, rec))
        gm = _full_eval_geomean_us(rec)
        if gm is not None:
            passing_fe_ids.add(rid)
            commit = _record_commit_id(rec)
            passing_fe_rows.append((sort_key, rid, commit, gm))

    passing_fe_rows.sort(key=lambda item: (item[0], item[1]))
    jumps: list[dict[str, Any]] = []
    best_us: float | None = None
    best_substantial_us: float | None = None
    last_fe_improve_ts: float | None = None
    last_substantial_fe_ts: float | None = None
    for ts, rid, commit, gm in passing_fe_rows:
        if best_us is None or gm < best_us * (1.0 - 1e-6):
            delta_pct = None if best_us is None else ((gm - best_us) / best_us) * 100.0
            jumps.append({
                "timestamp": ts,
                "gateway_record_id": rid,
                "kernel_commit_id": commit,
                "latency_us_geomean": gm,
                "delta_pct": delta_pct,
            })
            best_us = gm
            last_fe_improve_ts = ts
        if (
            best_substantial_us is None
            or gm <= best_substantial_us * (1.0 - MIN_SUBSTANTIAL_IMPROVE_RATIO)
        ):
            best_substantial_us = gm
            last_substantial_fe_ts = ts

    # Count probes after latest substantial (>= 5%) Full-Evaluate improvement
    # so tiny 1-3% local-tuning tweaks cannot reset [PIVOT CHECK] or record budget.
    reset_ts = last_substantial_fe_ts
    dev_since = 0
    eval_since = 0
    other_probe_since = 0
    for ts, _rid, rec in records:
        if reset_ts is not None and ts <= reset_ts:
            continue
        op = rec.get("operation")
        if op == "dev":
            dev_since += 1
        elif op == "evaluate":
            eval_since += 1
        elif op in {"command", "check", "profile"}:
            other_probe_since += 1

    # Count local non-milestone experiment creations since latest substantial FE improvement
    records_since_fe = 0
    for exp in experiments:
        if not isinstance(exp, Mapping):
            continue
        if exp.get("access") == "peer_read_only":
            continue
        gw_ids = exp.get("gateway_record_ids")
        gw_set = set(gw_ids) if isinstance(gw_ids, list) else set()
        if exp.get("category") == "milestone" and (gw_set & passing_fe_ids):
            continue
        exp_ts = _record_timestamp(exp)
        if reset_ts is None:
            records_since_fe += 1
        elif exp_ts is not None and exp_ts > reset_ts:
            records_since_fe += 1
        elif exp_ts is None and not (gw_set & passing_fe_ids):
            records_since_fe += 1

    # Match short title to each jump if an experiment cites its gateway_record_id
    title_by_gw: dict[str, str] = {}
    for exp in experiments:
        if not isinstance(exp, Mapping):
            continue
        name = exp.get("name")
        gw_ids = exp.get("gateway_record_ids")
        if isinstance(name, str) and name.strip() and isinstance(gw_ids, list):
            for gid in gw_ids:
                if isinstance(gid, str) and gid not in title_by_gw:
                    title_by_gw[gid] = " ".join(name.split())[:80]
    for jump in jumps:
        note = title_by_gw.get(jump["gateway_record_id"])
        if note:
            jump["note"] = note

    # Keep base + up to 5 latest jumps (max 6)
    if len(jumps) > 6:
        jumps = [jumps[0], *jumps[-5:]]

    return {
        "jumps": jumps,
        "best_fe_us": best_us,
        "last_fe_improve_ts": last_fe_improve_ts,
        "passing_fe_ids": passing_fe_ids,
        "dev_since_fe_improve": dev_since,
        "eval_since_fe_improve": eval_since,
        "probes_since_fe_improve": dev_since + eval_since + other_probe_since,
        "records_since_fe_improve": records_since_fe,
    }


def verified_wiki_query_ids(wiki_results_root: Path | None) -> set[str]:
    """Return real Wiki query IDs archived under a lineage's wiki/results directory."""
    if wiki_results_root is None or not wiki_results_root.is_dir():
        return set()
    found: set[str] = set()
    try:
        for entry in wiki_results_root.iterdir():
            name = entry.name
            if name.endswith(".json"):
                found.add(name[:-5])
            elif entry.is_dir():
                found.add(name)
    except OSError:
        return set()
    return found


def _queried_wiki_record_ids(wiki_results_root: Path | None) -> tuple[set[str], int]:
    """Return (record_ids_returned_in_results, total_query_count)."""
    if wiki_results_root is None or not wiki_results_root.is_dir():
        return set(), 0
    returned_ids: set[str] = set()
    total_queries = 0
    try:
        files = sorted(wiki_results_root.glob("*.json"))
    except OSError:
        return set(), 0
    for path in files:
        total_queries += 1
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if len(text) > 512 * 1024:
            text = text[:512 * 1024]
        try:
            data = json.loads(text)
        except ValueError:
            continue
        _collect_id_strings(data, returned_ids)
    return returned_ids, total_queries


def _collect_id_strings(obj: object, out: set[str]) -> None:
    if isinstance(obj, Mapping):
        val = obj.get("id")
        if isinstance(val, str) and "." in val:
            out.add(val)
        for child in obj.values():
            if isinstance(child, (Mapping, list)):
                _collect_id_strings(child, out)
    elif isinstance(obj, list):
        for item in obj[:200]:
            if isinstance(item, (Mapping, list)):
                _collect_id_strings(item, out)


def _load_hardware_identity_module(wiki_root: Path):
    mod_path = wiki_root / "tools" / "hardware_identity.py"
    if not mod_path.is_file():
        return None
    try:
        spec = importlib.util.spec_from_file_location("_aka_hw_identity", mod_path)
        if spec is None or spec.loader is None:
            return None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    except Exception:
        return None


def _resolve_target_hardware(
    campaign_root: Path,
    wiki_root: Path,
    *,
    platform: str | None = None,
    arch: str | None = None,
    dsl: str | None = None,
) -> dict[str, str | None]:
    """Read target platform/arch/dsl from campaign.json if not explicitly supplied."""
    if not (platform and arch and dsl):
        for ancestor in (campaign_root, *campaign_root.parents[:4]):
            cfile = ancestor / "campaign.json"
            if cfile.is_file():
                try:
                    data = json.loads(cfile.read_text(encoding="utf-8", errors="ignore"))
                except (OSError, ValueError):
                    break
                if isinstance(data, Mapping):
                    for section_key in ("settings", "runtime_configuration", "v0"):
                        sec = data.get(section_key)
                        if isinstance(sec, Mapping):
                            platform = platform or sec.get("platform") or sec.get("hardware")
                            arch = arch or sec.get("arch")
                            dsl = dsl or sec.get("framework") or sec.get("dsl")
                    platform = platform or data.get("platform") or data.get("hardware")
                    arch = arch or data.get("arch")
                    dsl = dsl or data.get("framework") or data.get("dsl")
                break

    vendor: str | None = None
    canon_arch: str | None = None
    canon_product: str | None = None

    hw_mod = _load_hardware_identity_module(wiki_root)
    if hw_mod is not None:
        identities = getattr(hw_mod, "HARDWARE_IDENTITIES", {})
        extract = getattr(hw_mod, "extract_product_names", None)
        legacy = getattr(hw_mod, "LEGACY_SPELLINGS", {})
        for raw in (platform, arch):
            if not isinstance(raw, str) or not raw.strip():
                continue
            compact = re.sub(r"[^a-z0-9]+", "", raw.casefold())
            compact = legacy.get(compact, compact)
            if compact in identities:
                canon_product = compact
                vendor = identities[compact].get("vendor")
                canon_arch = identities[compact].get("arch")
                break
            if callable(extract):
                found = extract(raw)
                if found:
                    canon_product = found[0]
                    vendor = identities[canon_product].get("vendor")
                    canon_arch = identities[canon_product].get("arch")
                    break

    return {
        "vendor": vendor,
        "arch": canon_arch or (str(arch).casefold() if arch else None),
        "product": canon_product,
        "dsl": str(dsl).casefold() if isinstance(dsl, str) and dsl else None,
        "sm_arch": str(arch).casefold() if isinstance(arch, str) and arch else None,
    }


def _read_best_kernel_source(workspace: Path) -> str:
    chunks: list[str] = []
    for ext in ("kernel.py", "*.cu", "*.cuh"):
        for path in sorted(workspace.glob(ext)):
            if not path.is_file() or path.name in {"reference.py", "input.py", "valid.py"}:
                continue
            try:
                chunks.append(path.read_text(encoding="utf-8", errors="ignore")[:120000])
            except OSError:
                continue
    return "\n".join(chunks)


def collect_wiki_coverage(
    workspace: Path,
    campaign_root: Path,
    wiki_results_root: Path | None,
    *,
    wiki_root: Path | None = None,
    platform: str | None = None,
    arch: str | None = None,
    dsl: str | None = None,
) -> dict[str, Any]:
    """Compute hardware-agnostic Wiki coverage from mounted gpu-wiki indexes."""
    if wiki_root is None:
        candidate = workspace / "gpu-wiki"
        if candidate.is_dir():
            wiki_root = candidate
    if wiki_root is None or not wiki_root.is_dir():
        return {}

    target = _resolve_target_hardware(
        campaign_root, wiki_root, platform=platform, arch=arch, dsl=dsl
    )
    t_vendor = target.get("vendor")
    t_arch = target.get("arch")
    t_product = target.get("product")
    t_dsl = target.get("dsl")
    t_sm = target.get("sm_arch")
    if not t_arch and not t_product:
        return {}

    queried_ids, total_queries = _queried_wiki_record_ids(wiki_results_root)
    kernel_src = _read_best_kernel_source(workspace)
    kernel_low = kernel_src.casefold()

    # Layer A: kernel_wiki target-hardware docs (exact scope match)
    kw_docs: list[dict[str, Any]] = []
    kw_index = wiki_root / "kernel_wiki" / "records" / "index.json"
    if kw_index.is_file():
        try:
            idx = json.loads(kw_index.read_text(encoding="utf-8", errors="ignore"))
        except (OSError, ValueError):
            idx = {}
        for rec in idx.get("records", []):
            if not isinstance(rec, Mapping) or rec.get("status") != "active":
                continue
            if rec.get("type") != "doc":
                continue
            scope = (rec.get("retrieval") or {}).get("scope") or {}
            archs = {str(a).casefold() for a in (scope.get("architectures") or [])}
            if scope.get("arch"):
                archs.add(str(scope["arch"]).casefold())
            scope_vendor = str(scope.get("vendor") or "").casefold()
            if t_vendor and scope_vendor and scope_vendor != t_vendor:
                continue
            if t_arch not in archs and (not t_product or t_product not in archs):
                continue
            rec_dsl = str(scope.get("dsl") or "any").casefold()
            if t_dsl and rec_dsl not in {"any", t_dsl}:
                continue
            rid = str(rec.get("id") or "")
            tags = [str(t) for t in ((rec.get("retrieval") or {}).get("technique_tags") or [])[:5]]
            kw_docs.append({
                "id": rid,
                "title": str(rec.get("title") or rid)[:72],
                "tags": tags,
                "queried": rid in queried_ids,
            })

    # Layer B: hardware_wiki instruction & arch-feature records (exact vendor+arch match)
    observed_prims: list[str] = []
    absent_prims: list[str] = []
    hw_index = wiki_root / "hardware_wiki" / "records" / "index.json"
    if hw_index.is_file():
        try:
            hidx = json.loads(hw_index.read_text(encoding="utf-8", errors="ignore"))
        except (OSError, ValueError):
            hidx = {}
        for rec in hidx.get("records", []):
            if not isinstance(rec, Mapping) or rec.get("status") != "current":
                continue
            rtype = rec.get("type")
            if rtype not in {"instruction", "arch-feature"}:
                continue
            rv = str(rec.get("vendor") or "").casefold()
            ra = str(rec.get("arch") or "").casefold()
            if t_vendor and rv != t_vendor:
                continue
            # Require exact arch match (or product match in available_products)
            avail_prods = {str(p).casefold() for p in (rec.get("available_products") or [])}
            if ra != t_arch and (not t_product or t_product not in avail_prods):
                # Avoid cross-vendor sm_arch confusion: never match by sm_arch alone if vendor unknown
                if not (t_vendor and rv == t_vendor and t_sm and t_sm in {str(s).casefold() for s in (rec.get("available_sm_arch") or [])}):
                    continue
            label = rec.get("mnemonic") if rtype == "instruction" else rec.get("feature")
            if not isinstance(label, str) or not label:
                continue
            if rtype == "instruction":
                if label.casefold() in kernel_low:
                    observed_prims.append(label)
                else:
                    absent_prims.append(label)
            else:
                # For arch-features, include in absent only if no instruction already covers it
                token = label.replace("-", " ").split()[0].casefold()
                if token and len(token) >= 3 and token in kernel_low:
                    if label not in observed_prims:
                        observed_prims.append(label)
                else:
                    if label not in absent_prims:
                        absent_prims.append(label)

    return {
        "target": target,
        "total_queries": total_queries,
        "kernel_wiki_docs": kw_docs[:5],
        "observed_primitives": observed_prims[:6],
        "absent_primitives": absent_prims[:6],
    }


def _full_eval_latencies_by_shape(record: Mapping[str, object]) -> dict[str, float]:
    """Extract positive per-shape latencies from a passing Full Evaluate record."""
    if record.get("operation") != "evaluate":
        return {}
    try:
        from aka.experiment.frontier import standard_full_evaluation
        parsed = standard_full_evaluation(dict(record))
        if isinstance(parsed, Mapping) and parsed.get("passed") is True:
            lats = parsed.get("latencies")
            if isinstance(lats, Mapping) and lats:
                return {str(k): float(v) for k, v in lats.items() if _finite_pos(v) is not None}
    except Exception:
        pass
    view = _extract_agent_view(record)
    if view.get("status") != "completed":
        return {}
    result = view.get("result")
    if not isinstance(result, Mapping):
        return {}
    if result.get("correct") is not True and result.get("all_pass") is not True:
        return {}
    by_shape = result.get("latency_us_by_shape")
    if isinstance(by_shape, Mapping) and by_shape:
        return {str(k): float(v) for k, v in by_shape.items() if _finite_pos(v) is not None}
    return {}


def _commit_source_text(workspace: Path, commit_id: str) -> str:
    """Read kernel.py text at a historical Git commit without touching the working tree."""
    if not commit_id or not (workspace / ".git").exists():
        return ""
    try:
        proc = subprocess.run(
            ["git", "-C", str(workspace), "show", f"{commit_id}:kernel.py"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode == 0:
            return proc.stdout[:120000]
    except Exception:
        pass
    return ""


def _commit_children_counts(workspace: Path, commits: set[str]) -> dict[str, int]:
    """Count direct child commits in the local Git DAG for each commit in `commits`."""
    counts = {c: 0 for c in commits}
    if not commits or not (workspace / ".git").exists():
        return counts
    try:
        proc = subprocess.run(
            ["git", "-C", str(workspace), "rev-list", "--all", "--parents", "-n", "500"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode != 0:
            return counts
        for line in proc.stdout.splitlines():
            parts = line.split()
            if len(parts) < 2:
                continue
            for parent in parts[1:]:
                if parent in counts:
                    counts[parent] += 1
    except Exception:
        pass
    return counts


def _worktree_by_commit(workspace: Path) -> dict[str, str]:
    """Map commit SHA -> retained scratch/worktrees/<slot> relative path when present."""
    wt_root = workspace / "scratch" / "worktrees"
    if not wt_root.is_dir():
        return {}
    mapping: dict[str, str] = {}
    try:
        entries = sorted(wt_root.iterdir())
    except OSError:
        return {}
    for entry in entries:
        if not entry.is_dir() or entry.is_symlink() or not (entry / ".git").is_file():
            continue
        try:
            proc = subprocess.run(
                ["git", "-C", str(entry), "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            if proc.returncode == 0:
                sha = proc.stdout.strip()
                if sha and sha not in mapping:
                    mapping[sha] = f"scratch/worktrees/{entry.name}"
        except Exception:
            continue
    return mapping


def build_candidate_archive(
    store: Any,
    visible_record_ids: Sequence[str] | set[str],
    workspace: Path,
    *,
    target_primitives: Sequence[str] = (),
    limit: int = 6,
) -> list[dict[str, Any]]:
    """Build a multi-dimensional archive of branchable historical commits.

    Selects up to `limit` distinct passing-Full-Evaluate commits across three roles:
    1. `top_geomean` (up to 2 lowest global GeoMean commits — exploitation leaders)
    2. `shape_specialist` (up to 2 commits winning the most individual Shapes — crossover parents)
    3. `arch_diverse` (MAP-Elites diversity over observed target-hardware Wiki primitives)

    Each entry carries Git DAG `children` count and retained `worktree` path (if any)
    so the Architect Agent can perform non-greedy parent selection, resume, or crossover.
    """
    best_by_commit: dict[str, dict[str, Any]] = {}
    for rid in sorted(visible_record_ids):
        try:
            rec = store.read(rid)
        except Exception:
            continue
        if not isinstance(rec, Mapping):
            continue
        gm = _full_eval_geomean_us(rec)
        if gm is None:
            continue
        commit = _record_commit_id(rec)
        if not commit:
            continue
        lats = _full_eval_latencies_by_shape(rec)
        prev = best_by_commit.get(commit)
        if prev is None or gm < prev["latency_us_geomean"]:
            best_by_commit[commit] = {
                "kernel_commit_id": commit,
                "gateway_record_id": rid,
                "latency_us_geomean": gm,
                "latencies": lats,
            }

    if not best_by_commit:
        return []

    # Per-shape Pareto winners across all passing-FE commits
    all_shapes: set[str] = set()
    for item in best_by_commit.values():
        all_shapes.update(item["latencies"].keys())
    shape_wins: dict[str, int] = {c: 0 for c in best_by_commit}
    for shape in sorted(all_shapes):
        best_c = None
        best_v = None
        for c, item in best_by_commit.items():
            v = item["latencies"].get(shape)
            if v is not None and (best_v is None or v < best_v):
                best_v = v
                best_c = c
        if best_c is not None:
            shape_wins[best_c] += 1

    # Hardware-agnostic primitive signature for each commit
    clean_prims = [str(p) for p in dict.fromkeys(target_primitives) if isinstance(p, str) and p]
    prim_by_commit: dict[str, list[str]] = {}
    for c in best_by_commit:
        if not clean_prims:
            prim_by_commit[c] = []
            continue
        src_low = _commit_source_text(workspace, c).casefold()
        prim_by_commit[c] = [p for p in clean_prims if p.casefold() in src_low]

    children_counts = _commit_children_counts(workspace, set(best_by_commit))
    wt_map = _worktree_by_commit(workspace)
    total_shapes = len(all_shapes)

    def _entry(commit: str, role: str) -> dict[str, Any]:
        item = best_by_commit[commit]
        row: dict[str, Any] = {
            "role": role,
            "kernel_commit_id": commit,
            "gateway_record_id": item["gateway_record_id"],
            "latency_us_geomean": item["latency_us_geomean"],
            "pareto_shape_wins": shape_wins.get(commit, 0),
            "total_shapes": total_shapes,
            "children": children_counts.get(commit, 0),
            "primitives": prim_by_commit.get(commit, [])[:4],
        }
        wt = wt_map.get(commit)
        if wt:
            row["worktree"] = wt
        return row

    selected: list[dict[str, Any]] = []
    chosen: set[str] = set()
    by_gm = sorted(best_by_commit, key=lambda c: (best_by_commit[c]["latency_us_geomean"], c))

    # 1. Top-2 global GeoMean leaders
    for c in by_gm[:2]:
        selected.append(_entry(c, "top_geomean"))
        chosen.add(c)

    # 2. Up to 2 per-shape Pareto specialists not yet selected
    specialists = sorted(
        (c for c in best_by_commit if c not in chosen and shape_wins.get(c, 0) > 0),
        key=lambda c: (-shape_wins[c], best_by_commit[c]["latency_us_geomean"], c),
    )
    for c in specialists[:2]:
        if len(selected) >= limit:
            break
        selected.append(_entry(c, "shape_specialist"))
        chosen.add(c)

    # 3. Remaining slots: MAP-Elites diversity by primitive signature (preferring novel primitives)
    if len(selected) < limit:
        covered_sigs = {tuple(prim_by_commit.get(c, [])) for c in chosen}
        best_per_sig: dict[tuple[str, ...], str] = {}
        for c in by_gm:
            if c in chosen:
                continue
            sig = tuple(prim_by_commit.get(c, []))
            if sig not in covered_sigs and sig not in best_per_sig:
                best_per_sig[sig] = c
        diverse = sorted(
            best_per_sig.values(),
            key=lambda c: (-len(prim_by_commit.get(c, [])), best_by_commit[c]["latency_us_geomean"], c),
        )
        for c in diverse:
            if len(selected) >= limit:
                break
            selected.append(_entry(c, "arch_diverse"))
            chosen.add(c)

    return selected


def select_key_findings(
    experiments: Sequence[Mapping[str, object]],
    *,
    limit: int = 8,
) -> list[dict[str, Any]]:
    """Select up to `limit` highest-signal concise findings for PROGRESS.md."""
    scored: list[tuple[int, int, dict[str, Any]]] = []
    for idx, exp in enumerate(experiments):
        if not isinstance(exp, Mapping):
            continue
        name = " ".join(str(exp.get("name") or "").split())
        if not name:
            continue
        cat = str(exp.get("category") or "note")
        neg_scope = exp.get("neg_scope")
        gw_ids = exp.get("gateway_record_ids")
        first_gw = gw_ids[0] if isinstance(gw_ids, list) and gw_ids and isinstance(gw_ids[0], str) else None
        prio = _CATEGORY_PRIORITY.get(cat, 3)
        seq = int(exp.get("sequence") or idx)
        scored.append((prio, -seq, {
            "category": cat,
            "neg_scope": neg_scope if isinstance(neg_scope, str) else None,
            "name": name[:96],
            "gateway_record_id": first_gw,
        }))
    scored.sort(key=lambda item: (item[0], item[1]))
    return [item[2] for item in scored[:limit]]


def render_progress_digest(
    digest: Mapping[str, object],
    *,
    max_bytes: int = MAX_DIGEST_BYTES,
) -> list[str]:
    """Render bounded factual digest sections for PROGRESS.md (<= max_bytes)."""
    if not isinstance(digest, Mapping) or not digest:
        return []

    sections: list[list[str]] = []

    jumps = digest.get("jumps")
    if isinstance(jumps, list) and jumps:
        sec = ["## Verified frontier jumps", ""]
        for item in jumps:
            if not isinstance(item, Mapping):
                continue
            commit = str(item.get("kernel_commit_id") or "")[:10] or "unknown"
            us = item.get("latency_us_geomean")
            delta = item.get("delta_pct")
            delta_s = "base" if delta is None else f"{float(delta):+.1f}%"
            gid = item.get("gateway_record_id") or "none"
            note = item.get("note")
            suffix = f" | {note}" if isinstance(note, str) and note else ""
            sec.append(f"- `{commit}` | {float(us):.2f} us ({delta_s}) | `{gid}`{suffix}")
        sec.append("")
        sections.append(sec)

    archive = digest.get("candidate_archive")
    if isinstance(archive, list) and archive:
        sec = ["## Candidate archive (branchable historical commits)", ""]
        for item in archive:
            if not isinstance(item, Mapping):
                continue
            commit = str(item.get("kernel_commit_id") or "")[:10]
            if not commit:
                continue
            role = str(item.get("role") or "candidate")
            us = item.get("latency_us_geomean")
            wins = int(item.get("pareto_shape_wins") or 0)
            tot = int(item.get("total_shapes") or 0)
            children = int(item.get("children") or 0)
            prims = [str(p) for p in (item.get("primitives") or []) if isinstance(p, str) and p][:3]
            wt = item.get("worktree")
            parts = [f"[{role}] `{commit}`", f"{float(us):.2f} us"]
            if tot > 0:
                parts.append(f"wins {wins}/{tot} shapes")
            parts.append(f"children={children}")
            if prims:
                parts.append("prims: " + ", ".join(f"`{p}`" for p in prims))
            if isinstance(wt, str) and wt:
                parts.append(f"wt: `{wt}`")
            sec.append("- " + " | ".join(parts))
        sec.append("")
        sections.append(sec)

    findings = digest.get("key_findings")
    if isinstance(findings, list) and findings:
        sec = ["## Key findings (concise digest; archive in `research-library/`)", ""]
        for item in findings:
            if not isinstance(item, Mapping):
                continue
            cat = str(item.get("category") or "note")
            scope = item.get("neg_scope")
            tag = f"[{cat}]"
            if cat == "falsification":
                tag += "[ATTEMPT_ONLY]" if scope != "capability_absent" else "[capability_absent]"
            name = str(item.get("name") or "")[:96]
            gid = item.get("gateway_record_id")
            gw_s = f" | `{gid}`" if isinstance(gid, str) and gid else ""
            sec.append(f"- {tag} {name}{gw_s}")
        sec.append("")
        sections.append(sec)

    wiki_cov = digest.get("wiki_coverage")
    wiki_cov = wiki_cov if isinstance(wiki_cov, Mapping) else {}
    dev_since = int(digest.get("dev_since_fe_improve") or 0)
    eval_since = int(digest.get("eval_since_fe_improve") or 0)
    probes_since = int(digest.get("probes_since_fe_improve") or 0)
    recs_since = int(digest.get("records_since_fe_improve") or 0)
    max_recs = int(digest.get("max_unimproved_records") or MAX_UNIMPROVED_RECORDS)

    cov_lines: list[str] = []
    obs = wiki_cov.get("observed_primitives") or []
    abs_p = wiki_cov.get("absent_primitives") or []
    docs = wiki_cov.get("kernel_wiki_docs") or []
    if obs:
        cov_lines.append("- Hardware Wiki primitives observed in current kernel: " + ", ".join(f"`{p}`" for p in obs))
    if abs_p:
        cov_lines.append("- Hardware Wiki primitives absent from current kernel: " + ", ".join(f"`{p}`" for p in abs_p))
    for doc in docs:
        if not isinstance(doc, Mapping):
            continue
        status = "queried" if doc.get("queried") else "not yet queried"
        tags = doc.get("tags") or []
        tag_s = f" ({', '.join(tags)})" if tags else ""
        cov_lines.append(f"- Target-hardware Wiki doc `{doc.get('id')}`{tag_s}: {status}")
    if probes_since > 0 or recs_since > 0:
        total_q = wiki_cov.get("total_queries")
        wiki_s = f" | Wiki queries so far: {total_q}" if isinstance(total_q, int) else ""
        cov_lines.append(
            f"- Measurements since last Full-Eval improvement: {dev_since} dev, {eval_since} evaluate "
            f"(records without improvement: {recs_since}/{max_recs}){wiki_s}"
        )
    if probes_since >= STAGNATION_PROBE_THRESHOLD or recs_since >= max_recs:
        cov_lines.append(
            "- **[PIVOT CHECK]** Frontier unchanged across recent measurements; check untested "
            "hardware Wiki mechanisms (when Wiki is enabled) or test a structural redesign before further local tuning."
        )
    if cov_lines:
        sections.append(["## Target-hardware Wiki coverage & stagnation", "", *cov_lines, ""])

    # Assemble within hard byte cap cleanly on line boundaries
    out: list[str] = []
    used = 0
    for sec in sections:
        for line in sec:
            cost = len((line + "\n").encode("utf-8"))
            if used + cost > max_bytes:
                return out
            out.append(line)
            used += cost
    return out
