#!/usr/bin/env python
"""Preflight for a CRE-DesignBench array run. Fails loudly, before any GPU is booked.

A 37-job array that dies on a missing import at task 12 has already burned an hour
of GPU and produced a results tree that is half real. Everything here is cheap and
answers one question: would a job launched right now find what it needs?

Run inside the target worktree, AFTER sourcing its own activate_grelu.sh:
    ./scripts/assert_agenticcre_tree.sh && python scripts/run4-triage/preflight.py
Exit 0 = clear to launch. Exit 1 = at least one BLOCKER.
"""
import importlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
rows = []          # (severity, name, detail)   severity: BLOCK | WARN | OK


def check(sev, name, detail):
    rows.append((sev, name, detail))


def imp(mod, why, blocking=True):
    try:
        m = importlib.import_module(mod)
        v = getattr(m, "__version__", "")
        check("OK", f"import {mod}", f"{v}  ({why})")
        return m
    except Exception as exc:                                   # noqa: BLE001
        check("BLOCK" if blocking else "WARN", f"import {mod}",
              f"{type(exc).__name__}: {exc}  ({why})")
        return None


# --- 1. which tree, which commit -------------------------------------------
try:
    import agenticcre
    where = Path(agenticcre.__file__).resolve()
    inside = str(where).startswith(str(REPO))
    check("OK" if inside else "BLOCK", "agenticcre resolves",
          f"{where}{'' if inside else '  <-- OUTSIDE ' + str(REPO)}")
except Exception as exc:                                       # noqa: BLE001
    check("BLOCK", "agenticcre resolves", f"{type(exc).__name__}: {exc}")

sha = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"],
                     capture_output=True, text=True).stdout.strip()
dirty = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain"],
                       capture_output=True, text=True).stdout.strip()
check("OK" if not dirty else "WARN", "commit under test",
      f"{sha}{' (WORKTREE DIRTY — the run would not be reproducible)' if dirty else ' (clean)'}")

# --- 2. the imports every task actually makes ------------------------------
imp("torch", "GPU oracle")
imp("grelu", "gReLU oracles + in-loop mutate")
imp("anndata", "atlas / checkpoint task tables")
imp("scanpy", "DE analysis", blocking=False)
imp("cellxgene_census", "mammalian celltype resolution", blocking=False)
imp("polygraph", "naturalness / OOD scoring (D14)", blocking=False)
imp("pyjaspar", "motif scanning (D04)", blocking=False)
imp("claude_agent_sdk", "the agent itself")

t = None
try:
    import torch as t
    check("OK" if t.cuda.is_available() else "WARN", "CUDA",
          f"available={t.cuda.is_available()} devices={t.cuda.device_count() if t.cuda.is_available() else 0}")
except Exception:                                              # noqa: BLE001
    pass

# --- 3. data the tasks read ------------------------------------------------
try:
    from agenticcre.data import paths as _p
    for key in ("decima_checkpoint", "zebrahub_master", "zebrafish_fasta", "zebrafish_gtf"):
        try:
            v = _p.resolve(key)
        except Exception as exc:                               # noqa: BLE001
            check("WARN", f"path {key}", f"unresolved: {exc}")
            continue
        if not v:
            check("WARN", f"path {key}", "not configured")
        elif Path(v).exists():
            check("OK", f"path {key}", str(v))
        else:
            check("BLOCK", f"path {key}", f"CONFIGURED BUT MISSING: {v}")
except Exception as exc:                                       # noqa: BLE001
    check("WARN", "data paths", f"{type(exc).__name__}: {exc}")

vocab = REPO / "data/atlases/zebrahub_head_vocabulary.json"
check("OK" if vocab.exists() else "WARN", "head vocabulary", str(vocab))

# --- 4. output location, and whether it would clobber ----------------------
out = Path(os.environ.get("AGENTICCRE_SLURM_OUTPUT_DIR", REPO / "results/cre-designbench"))
run = out / os.environ.get("RUN4_NAME", "run4")
if run.exists() and any(run.rglob("*")):
    check("BLOCK", "output dir", f"{run} EXISTS AND IS NOT EMPTY — would mix with an earlier run")
else:
    check("OK", "output dir", f"{run} (free)")
try:
    st = os.statvfs(out.parent if out.parent.exists() else REPO)
    free_gb = st.f_bavail * st.f_frsize / 2**30
    check("OK" if free_gb > 200 else "WARN", "disk free", f"{free_gb:,.0f} GB at {out}")
except Exception:                                              # noqa: BLE001
    pass

# --- 5. credentials + the caps that stop a runaway -------------------------
check("OK" if os.environ.get("ANTHROPIC_API_KEY") else "BLOCK", "ANTHROPIC_API_KEY",
      "set" if os.environ.get("ANTHROPIC_API_KEY") else "UNSET — the agent cannot authenticate")
for var, want in (("AGENTICCRE_MAX_OPT_ITERS", "20"), ("AGENTICCRE_MAX_OPT_INITS", "2")):
    got = os.environ.get(var)
    check("OK" if got else "WARN", var, got or f"unset here; submit_bench.slurm defaults it to {want}")
check("OK" if shutil.which("sbatch") else "BLOCK", "sbatch", shutil.which("sbatch") or "not on PATH")

# --- report ----------------------------------------------------------------
order = {"BLOCK": 0, "WARN": 1, "OK": 2}
rows.sort(key=lambda r: (order[r[0]], r[1]))
w = max(len(r[1]) for r in rows)
print("=" * 78)
print(f"PREFLIGHT — {REPO.name} @ {sha}")
print("=" * 78)
for sev, name, detail in rows:
    print(f"  [{sev:5s}] {name:{w}s}  {detail}")
nb = sum(1 for r in rows if r[0] == "BLOCK")
nw = sum(1 for r in rows if r[0] == "WARN")
print("-" * 78)
print(f"  {nb} blocker(s), {nw} warning(s), {len(rows) - nb - nw} ok")
print("  " + ("NOT CLEAR TO LAUNCH" if nb else "clear to launch"))
sys.exit(1 if nb else 0)
