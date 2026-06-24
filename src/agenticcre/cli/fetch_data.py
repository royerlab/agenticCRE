"""`agenticcre fetch-data` — manifest-driven downloader for external data + models.

Stages the artifacts declared in ``agenticcre/data/data_manifest.yaml`` into the
local cache (``AGENTICCRE_DATA_DIR`` or the platform cache dir) so the tools
resolve them via :mod:`agenticcre.paths`. Honors existing env overrides first
(an artifact already satisfied by an env var or the legacy/HPC path is skipped).

Backends by ``source.type``:
  hf_model / hf_dataset  -> huggingface_hub.hf_hub_download (resumable, cached)
  url                    -> streaming HTTP download (+ optional gunzip, .fai)
  zenodo                 -> DOI -> record -> file (stub until DOIs are assigned)
  census_api             -> no download (remote API)
  in_package             -> shipped with the package (nothing to fetch)

Offline-safe operations (no network): ``--list``, ``--dry-run``, ``--check``.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import List, Optional

import typer
from rich.console import Console
from rich.table import Table

from agenticcre import paths

console = Console()

# ---------------------------------------------------------------------------
# Pure helpers (unit-testable, no network)
# ---------------------------------------------------------------------------

def _env_candidates(rec: dict) -> List[str]:
    evs = []
    if rec.get("env_var"):
        evs.append(rec["env_var"])
    evs.extend(rec.get("env_aliases", []) or [])
    return evs


def artifact_status(name: str) -> dict:
    """Resolution status for one artifact (no network).

    status ∈ {satisfied-env, cached, legacy-hpc, in-package, managed-grelu,
              needs-download, no-source}
    """
    rec = paths.artifact(name) or {}
    src = rec.get("source", {}) or {}
    stype = src.get("type")
    out = {
        "name": name,
        "kind": rec.get("kind", "?"),
        "tier": rec.get("tier", "?"),
        "source": stype or ("managed:" + rec["managed_by"] if rec.get("managed_by") else "?"),
        "dest": rec.get("dest", ""),
        "status": "needs-download",
        "path": "",
    }

    if rec.get("managed_by"):
        out["status"] = "managed-grelu"
        return out
    if stype == "in_package":
        out["status"] = "in-package"
        return out
    if stype == "census_api":
        out["status"] = "census-api"
        return out

    # env override?
    for ev in _env_candidates(rec):
        v = os.environ.get(ev)
        if v and Path(v).expanduser().exists():
            out.update(status="satisfied-env", path=f"${ev}={v}")
            return out
    # cache?
    cp = paths.cache_path(name)
    if cp.exists():
        out.update(status="cached", path=str(cp))
        return out
    # legacy/HPC?
    legacy = rec.get("legacy_default")
    if legacy and Path(legacy).expanduser().exists():
        out.update(status="legacy-hpc", path=legacy)
        return out

    if not stype:
        out["status"] = "no-source"
    return out


def select(tier: Optional[int], names: Optional[List[str]]) -> List[str]:
    if names:
        all_names = set(paths.list_artifacts())
        unknown = [n for n in names if n not in all_names]
        if unknown:
            raise typer.BadParameter(f"unknown artifact(s): {', '.join(unknown)}")
        return list(names)
    return paths.list_artifacts(tier=tier)


def _sha256(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Download backends (network; not exercised by the offline test suite)
# ---------------------------------------------------------------------------

def _download_url(rec: dict, dest: Path) -> None:
    import gzip
    import shutil
    import urllib.request

    src = rec["source"]
    url = src["url"]
    if not url or url.startswith("TBD"):
        raise RuntimeError(f"source.url is not set yet for this artifact ({url!r})")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    console.print(f"  downloading {url} -> {dest}")
    with urllib.request.urlopen(url) as resp, open(tmp, "wb") as out:  # noqa: S310
        shutil.copyfileobj(resp, out)
    if src.get("gunzip") and url.endswith(".gz"):
        with gzip.open(tmp, "rb") as gz, open(dest, "wb") as out:
            shutil.copyfileobj(gz, out)
        tmp.unlink()
    else:
        tmp.replace(dest)


def _download_hf(rec: dict, dest: Path) -> None:
    from huggingface_hub import hf_hub_download

    src = rec["source"]
    repo_id = src["repo_id"]
    if repo_id.startswith("TBD"):
        raise RuntimeError(f"source.repo_id not assigned yet ({repo_id!r})")
    repo_type = "dataset" if src["type"] == "hf_dataset" else "model"
    token = os.environ.get("HF_TOKEN") or os.environ.get("HUGGINGFACE_HUB_TOKEN")
    dest.parent.mkdir(parents=True, exist_ok=True)
    hf_hub_download(
        repo_id=repo_id, filename=src["filename"], repo_type=repo_type,
        local_dir=str(dest.parent), token=token,
    )


def _download(name: str) -> None:
    rec = paths.artifact(name) or {}
    stype = (rec.get("source") or {}).get("type")
    dest = paths.cache_path(name)
    if stype == "url":
        _download_url(rec, dest)
    elif stype in ("hf_model", "hf_dataset"):
        _download_hf(rec, dest)
    elif stype == "zenodo":
        raise RuntimeError(
            f"'{name}': Zenodo DOI not assigned yet (source.doi=TBD). "
            "Set the DOI in data_manifest.yaml once the record is published."
        )
    else:
        raise RuntimeError(f"'{name}': no downloadable source (type={stype}).")


# ---------------------------------------------------------------------------
# CLI command
# ---------------------------------------------------------------------------

def fetch_data(
    tier: Optional[int] = typer.Option(None, "--tier", help="Only artifacts in this tier (1=data, 2=checkpoints)."),
    artifact: Optional[List[str]] = typer.Option(None, "--artifact", "-a", help="Fetch specific artifact(s) by name (repeatable)."),
    data_dir: Optional[str] = typer.Option(None, "--data-dir", help="Override AGENTICCRE_DATA_DIR for this run."),
    list_only: bool = typer.Option(False, "--list", help="List manifest artifacts + resolution status and exit."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show what would be fetched; download nothing."),
    check: bool = typer.Option(False, "--check", help="Verify sha256 of cached artifacts (where known)."),
    force: bool = typer.Option(False, "--force", help="Re-download even if already satisfied."),
):
    """Stage external data + model checkpoints into the local cache."""
    if data_dir:
        os.environ[paths.ENV_DATA_DIR] = data_dir
    console.print(f"[bold]Data dir:[/bold] {paths.data_dir()}")

    names = select(tier, artifact)
    statuses = [artifact_status(n) for n in names]

    if list_only or dry_run:
        table = Table(title="AgenticCRE data manifest" + (" (dry-run)" if dry_run else ""))
        for col in ("artifact", "tier", "kind", "source", "status", "where"):
            table.add_column(col, overflow="fold")
        color = {"satisfied-env": "green", "cached": "green", "in-package": "green",
                 "managed-grelu": "cyan", "census-api": "cyan", "legacy-hpc": "yellow",
                 "needs-download": "red", "no-source": "red"}
        for s in statuses:
            st = s["status"]
            table.add_row(s["name"], str(s["tier"]), s["kind"], str(s["source"]),
                          f"[{color.get(st,'white')}]{st}[/]", s["path"])
        console.print(table)
        if dry_run:
            todo = [s["name"] for s in statuses if s["status"] == "needs-download"]
            console.print(f"\n[bold]Would download:[/bold] {todo or 'nothing (all satisfied)'}")
        return

    if check:
        problems = 0
        for n in names:
            rec = paths.artifact(n) or {}
            want = rec.get("sha256")
            cp = paths.cache_path(n)
            if not want or want == "TBD":
                continue
            if not cp.exists():
                console.print(f"[yellow]missing[/] {n}")
                problems += 1
                continue
            got = _sha256(cp)
            ok = got == want
            console.print(f"[{'green' if ok else 'red'}]{'ok' if ok else 'MISMATCH'}[/] {n}")
            problems += 0 if ok else 1
        if not any((paths.artifact(n) or {}).get("sha256", "TBD") not in (None, "TBD") for n in names):
            console.print("[dim]No checksums recorded yet (all sha256: TBD).[/dim]")
        raise typer.Exit(1 if problems else 0)

    # actual fetch
    fetched, skipped, failed = [], [], []
    for s in statuses:
        n = s["status"]
        name = s["name"]
        if s["status"] in ("managed-grelu", "in-package", "census-api"):
            skipped.append(f"{name} ({s['status']})")
            continue
        if s["status"] in ("satisfied-env", "cached", "legacy-hpc") and not force:
            skipped.append(f"{name} ({s['status']})")
            continue
        try:
            _download(name)
            fetched.append(name)
        except Exception as e:  # noqa: BLE001
            console.print(f"[red]failed[/] {name}: {e}")
            failed.append(name)
    console.print(f"\n[green]fetched[/]: {fetched or '-'}")
    console.print(f"[dim]skipped[/]: {skipped or '-'}")
    if failed:
        console.print(f"[red]failed[/]: {failed}")
        raise typer.Exit(1)


def register(app: "typer.Typer") -> None:
    """Attach the command to a parent Typer app as ``fetch-data``."""
    app.command("fetch-data")(fetch_data)


# Standalone entry: `python -m agenticcre.cli.fetch_data fetch-data --list`
_standalone = typer.Typer(add_completion=False)
_standalone.command("fetch-data")(fetch_data)

if __name__ == "__main__":
    _standalone()
