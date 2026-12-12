"""`agenticcre fetch-data` — manifest-driven downloader for external data + models.

Stages the artifacts declared in ``agenticcre/data/data_manifest.yaml`` into the
local cache (``AGENTICCRE_DATA_DIR`` or the platform cache dir) so the tools
resolve them via :mod:`agenticcre.paths`. Honors existing env overrides first
(an artifact already satisfied by an env var or the legacy/HPC path is skipped).

Backends by ``source.type``:
  hf_model / hf_dataset  -> huggingface_hub.hf_hub_download (resumable, cached)
  url                    -> streaming HTTP download (+ optional gunzip, .fai)
  zenodo                 -> REST record -> file link + publisher MD5, then stream
  github_archive         -> unpack a commit-pinned GitHub subtree (checksum covers only ``dest``)
  census_api             -> no download (remote API)
  in_package             -> shipped with the package (nothing to fetch)
  unpublished / external -> stage the exact artifact locally

Every download is checksum-verified before it counts as fetched. A record pins
its own digest with ``checksum: "<algo>:<hex>"`` (``md5`` or ``sha256``; the
legacy ``sha256:`` key still works). When a record pins none, the Zenodo
backend falls back to the MD5 the REST API publishes, so verification is never
skipped silently — an unverifiable download says so, loudly.

Offline-safe operations (no network): ``--list``, ``--dry-run``, ``--check``.

``--check`` compares each selected artifact with the checksum in the manifest. It
prints one line for each artifact that has none. It exits 1 when a check fails, when
it verified no artifact, and when an artifact has no recorded checksum and either you
named it with ``--artifact`` or its file is in the cache. An artifact with no
checksum and no file is listed. It does not change the exit code.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from typing import List, Optional, Tuple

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
              needs-download, unavailable-source, no-source}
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
        "source_error": source_unavailability(rec),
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
    elif out["source_error"]:
        out["status"] = "unavailable-source"
        out["path"] = out["source_error"]
    return out


def source_unavailability(rec: dict) -> Optional[str]:
    """Explain incomplete download metadata without probing a network source.

    A configured URL is not proof that a remote artifact is reachable or valid.
    Local staged data can remain usable even when publication is still pending.
    """
    src = rec.get("source", {}) or {}
    kind = src.get("type")
    if kind == "unpublished":
        return "No verified public download for this exact artifact."
    if kind == "zenodo" and zenodo_record_id(src) is None:
        return "No published Zenodo record_id; source DOI is missing or a placeholder."
    if kind == "github_archive":
        for field in ("repo", "commit", "subdir"):
            value = src.get(field)
            if _is_placeholder(value) or "..." in str(value):
                return f"GitHub archive source.{field} is missing or a placeholder."
        if not re.fullmatch(r"[0-9a-fA-F]{40}", str(src["commit"])):
            return "GitHub archive source.commit must be a full 40-character hex SHA."
    if kind == "url":
        url = src.get("url")
        if _is_placeholder(url) or "..." in str(url):
            return "Public download URL is missing, a placeholder, or truncated."
    if kind in ("hf_model", "hf_dataset"):
        if _is_placeholder(src.get("repo_id")) or _is_placeholder(src.get("filename")):
            return "Hugging Face repository or filename is missing or a placeholder."
    if kind == "external":
        message = "Externally supplied artifact; automatic download is unavailable."
        return f"{message} Provider: {src['url']}." if src.get("url") else message
    return None


def select(tier: Optional[int], names: Optional[List[str]]) -> List[str]:
    if names:
        all_names = set(paths.list_artifacts())
        unknown = [n for n in names if n not in all_names]
        if unknown:
            raise typer.BadParameter(f"unknown artifact(s): {', '.join(unknown)}")
        return list(names)
    return paths.list_artifacts(tier=tier)


class ChecksumError(RuntimeError):
    """A downloaded file did not match the digest it was supposed to have."""


# Zenodo publishes MD5 and spells it "md5:<hex>" in its REST API; the manifest
# originally declared sha256. Accept both, in Zenodo's own spelling, so a digest
# can be pasted straight out of the record with no conversion step.
SUPPORTED_ALGOS = ("md5", "sha256")
_HEXLEN_TO_ALGO = {32: "md5", 64: "sha256"}


def _is_placeholder(value) -> bool:
    """True for an unset manifest field: missing, blank, or TBD."""
    if value is None:
        return True
    s = str(value).strip()
    return not s or s.upper().startswith("TBD")


def parse_checksum(value) -> Optional[Tuple[str, str]]:
    """``"md5:<hex>"`` / bare hex -> ``(algo, hex)``; ``None`` if unusable.

    Returns ``None`` rather than raising for a placeholder or an algorithm we
    cannot compute, so a caller can tell "no digest declared" from "digest is
    wrong" — those two need different handling and must never be conflated.
    """
    if _is_placeholder(value):
        return None
    s = str(value).strip()
    if ":" in s:
        algo, _, hexval = s.partition(":")
        algo = algo.strip().lower()
    else:
        hexval = s
        algo = _HEXLEN_TO_ALGO.get(len(s))
    hexval = hexval.strip().lower()
    if algo not in SUPPORTED_ALGOS:
        return None
    if not hexval or not re.fullmatch(r"[0-9a-f]+", hexval):
        return None
    return algo, hexval


def expected_checksum(rec: dict) -> Optional[Tuple[str, str]]:
    """The digest a manifest record pins, preferring ``checksum`` over ``sha256``."""
    return parse_checksum(rec.get("checksum")) or parse_checksum(rec.get("sha256"))


def _digest(path: Path, algo: str = "sha256", chunk: int = 1 << 20) -> str:
    h = hashlib.new(algo)
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def _sha256(path: Path, chunk: int = 1 << 20) -> str:
    """Kept for callers that predate multi-algorithm support."""
    return _digest(path, "sha256", chunk)


def verify_file(path: Path, expected: Tuple[str, str], *, delete_on_mismatch: bool = False) -> str:
    """Return the computed digest, or raise :class:`ChecksumError`.

    ``delete_on_mismatch`` removes the bad file so the next ``--list`` reports
    ``needs-download`` instead of ``cached`` — a corrupt file that answers
    "cached" is worse than no file at all.
    """
    algo, want = expected
    got = _digest(path, algo)
    if got == want:
        return got
    if delete_on_mismatch:
        try:
            path.unlink()
        except OSError:  # pragma: no cover - best effort
            pass
    raise ChecksumError(
        f"{algo} mismatch for {path}: expected {want}, got {got}"
        + (" (corrupt file deleted)" if delete_on_mismatch else "")
    )


# ---------------------------------------------------------------------------
# Download backends (network; not exercised by the offline test suite)
# ---------------------------------------------------------------------------

def _stream_to(url: str, dest: Path, *, gunzip: bool = False) -> None:
    """Stream ``url`` into ``dest`` via a ``.part`` file, optionally gunzipping."""
    import gzip
    import shutil
    import urllib.request

    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    console.print(f"  downloading {url}\n           -> {dest}")
    with urllib.request.urlopen(url) as resp, open(tmp, "wb") as out:  # noqa: S310
        shutil.copyfileobj(resp, out)
    if gunzip:
        with gzip.open(tmp, "rb") as gz, open(dest, "wb") as out:
            shutil.copyfileobj(gz, out)
        tmp.unlink()
    else:
        tmp.replace(dest)


def _download_url(rec: dict, dest: Path) -> None:
    src = rec["source"]
    url = src["url"]
    if _is_placeholder(url):
        raise RuntimeError(f"source.url is not set yet for this artifact ({url!r})")
    _stream_to(url, dest, gunzip=bool(src.get("gunzip")) and url.endswith(".gz"))


def github_archive_url(src: dict) -> str:
    return f"https://codeload.github.com/{src['repo']}/tar.gz/{src['commit']}"


def _download_github_archive(rec: dict, dest: Path, target_dir: Path) -> None:
    """Stage only the selected subtree, then publish it with its entry file."""
    import shutil
    import tarfile

    src = rec["source"]
    repo = src["repo"].rsplit("/", 1)[-1]
    prefix = f"{repo}-{src['commit']}/{src['subdir']}/"
    staging = target_dir.with_name(target_dir.name + ".staging")
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    try:
        archive = staging / "source.tar.gz"
        _stream_to(github_archive_url(src), archive)
        tree = staging / "tree"
        with tarfile.open(archive, "r:gz") as tar:
            for member in tar:
                if not member.name.startswith(prefix) or not (member.isfile() or member.isdir()):
                    continue
                relative = Path(member.name[len(prefix):])
                if relative.anchor or ".." in relative.parts:
                    continue
                out = tree / relative
                if member.isdir():
                    out.mkdir(parents=True, exist_ok=True)
                else:
                    out.parent.mkdir(parents=True, exist_ok=True)
                    with tar.extractfile(member) as data, out.open("xb") as file:
                        shutil.copyfileobj(data, file)

        entry = dest.relative_to(target_dir)
        if not (tree / entry).is_file():
            raise RuntimeError(f"GitHub archive is missing {prefix}{entry}")
        if target_dir.exists():
            target_dir.rename(staging / "previous")
        tree.replace(target_dir)
    finally:
        shutil.rmtree(staging)


# ---- Zenodo ----------------------------------------------------------------
# Implemented against the REST record rather than as a bare `url` entry for two
# reasons. The record carries the publisher MD5 in the same response as the
# download link, so a file can be verified before anyone has pasted a digest
# into the manifest. And a record holds many files (20348536 holds 18
# checkpoints), so the entry has to select one by name regardless.

ZENODO_API = "https://zenodo.org/api/records"


def zenodo_record_id(src: dict) -> Optional[str]:
    """Record id from ``record_id``, else parsed out of ``doi``."""
    rid = src.get("record_id")
    if not _is_placeholder(rid):
        return str(rid).strip()
    doi = src.get("doi")
    if _is_placeholder(doi):
        return None
    m = re.search(r"zenodo\.(\d+)", str(doi))
    return m.group(1) if m else None


def zenodo_file_url(record_id: str, filename: str) -> str:
    """Direct download URL, used when the REST record cannot be read."""
    from urllib.parse import quote

    return f"https://zenodo.org/records/{record_id}/files/{quote(filename)}?download=1"


def pick_zenodo_file(record: dict, filename: str) -> dict:
    """The record entry whose ``key`` is ``filename``.

    Raises with the available names listed — a typo in ``source.filename`` is
    the likeliest failure here, and the fix is unguessable without them.
    """
    files = record.get("files") or []
    for entry in files:
        if entry.get("key") == filename:
            return entry
    available = ", ".join(sorted(str(f.get("key")) for f in files)) or "(none)"
    raise RuntimeError(
        f"Zenodo record has no file named {filename!r}. Available: {available}"
    )


def _http_json(url: str, timeout: int = 30) -> dict:
    import urllib.request

    with urllib.request.urlopen(url, timeout=timeout) as resp:  # noqa: S310
        return json.loads(resp.read().decode("utf-8"))


def _download_zenodo(rec: dict, dest: Path) -> Optional[Tuple[str, str]]:
    """Fetch one file from a Zenodo record; return the publisher digest if known."""
    src = rec["source"]
    record_id = zenodo_record_id(src)
    if not record_id:
        raise RuntimeError(
            "Zenodo source needs `record_id` (or a `doi` of the form "
            f"10.5281/zenodo.<id>); got record_id={src.get('record_id')!r} "
            f"doi={src.get('doi')!r}."
        )
    filename = src.get("filename")
    if _is_placeholder(filename):
        raise RuntimeError(
            f"Zenodo record {record_id} holds several files; set `source.filename` "
            "to the one this artifact means."
        )

    url = zenodo_file_url(record_id, filename)
    published = None
    try:
        record = _http_json(f"{ZENODO_API}/{record_id}")
    except Exception as exc:  # noqa: BLE001 - network/parse; fall back to the direct URL
        console.print(
            f"  [yellow]could not read the Zenodo record ({exc}); using the direct file URL[/]"
        )
    else:
        entry = pick_zenodo_file(record, filename)
        url = (entry.get("links") or {}).get("self") or url
        published = parse_checksum(entry.get("checksum"))

    _stream_to(url, dest)
    return published


def _download_hf(rec: dict, dest: Path) -> None:
    from huggingface_hub import hf_hub_download

    src = rec["source"]
    repo_id = src["repo_id"]
    if repo_id.startswith("TBD"):
        raise RuntimeError(f"source.repo_id not assigned yet ({repo_id!r})")
    repo_type = "dataset" if src["type"] == "hf_dataset" else "model"
    token = os.environ.get("HF_TOKEN") or os.environ.get("HUGGINGFACE_HUB_TOKEN")
    dest.parent.mkdir(parents=True, exist_ok=True)
    got = Path(hf_hub_download(
        repo_id=repo_id, filename=src["filename"], repo_type=repo_type,
        local_dir=str(dest.parent), token=token,
    ))
    # hf_hub_download keeps the REPO filename, which is rarely the manifest
    # `dest` basename. Without this move the file lands next to `dest`, every
    # later status says needs-download, and nothing reports a problem.
    if got.resolve() != dest.resolve():
        dest.parent.mkdir(parents=True, exist_ok=True)
        got.replace(dest)


def _download(name: str) -> None:
    rec = paths.artifact(name) or {}
    stype = (rec.get("source") or {}).get("type")
    source_error = source_unavailability(rec)
    if source_error:
        override = rec.get("env_var", "the documented environment override")
        guidance = ("" if stype == "external" else
                    " Otherwise this capability requires maintainer publication.")
        raise RuntimeError(
            f"'{name}' is unavailable for automatic download: {source_error} "
            f"Supply a compatible local artifact via {override}.{guidance}"
        )
    dest = paths.cache_path(name)
    published = None
    if stype == "url":
        _download_url(rec, dest)
    elif stype in ("hf_model", "hf_dataset"):
        _download_hf(rec, dest)
    elif stype == "zenodo":
        published = _download_zenodo(rec, dest)
    elif stype == "github_archive":
        target_dir = paths.cache_dir_path(name)
        if target_dir is None:
            raise RuntimeError(f"'{name}': github_archive requires a dest_dir.")
        if target_dir not in dest.parents or ".." in dest.relative_to(target_dir).parts:
            raise RuntimeError(f"'{name}': dest must be a file inside dest_dir.")
        _download_github_archive(rec, dest, target_dir)
    else:
        raise RuntimeError(f"'{name}': no downloadable source (type={stype}).")

    # The manifest digest is the pin the maintainer chose, so it wins. The
    # publisher digest is the backstop for the window before anyone records one.
    expected = expected_checksum(rec) or published
    if expected is None:
        console.print(
            f"  [yellow]UNVERIFIED[/] {name}: no `checksum:` in the manifest and the "
            "source published none. Record one before trusting this file."
        )
        return
    algo, _ = expected
    got = verify_file(dest, expected, delete_on_mismatch=True)
    source = "manifest" if expected_checksum(rec) else "zenodo-published"
    console.print(f"  [green]{algo} ok[/] ({source}) {got}")

    src_name = (rec.get("source") or {}).get("filename")
    if src_name and src_name != dest.name:
        console.print(
            f"  [dim]saved as {dest.name} (renamed from {src_name}; the loader globs "
            "**/*epoch*.ckpt)[/dim]"
        )


# ---------------------------------------------------------------------------
# CLI command
# ---------------------------------------------------------------------------

def fetch_data(
    tier: Optional[int] = typer.Option(None, "--tier", help="Only artifacts in this tier (1=data, 2=checkpoints)."),
    artifact: Optional[List[str]] = typer.Option(None, "--artifact", "-a", help="Fetch specific artifact(s) by name (repeatable)."),
    data_dir: Optional[str] = typer.Option(None, "--data-dir", help="Override AGENTICCRE_DATA_DIR for this run."),
    list_only: bool = typer.Option(False, "--list", help="List manifest artifacts + resolution status and exit."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show what would be fetched; download nothing."),
    check: bool = typer.Option(
        False, "--check",
        help="Verify the checksum of cached artifacts. Exit 1 if a check fails or nothing "
             "was verified. Also exit 1 if an artifact that you named, or that is in the "
             "cache, has no recorded checksum.",
    ),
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
                 "needs-download": "red", "no-source": "red", "unavailable-source": "red"}
        for s in statuses:
            st = s["status"]
            table.add_row(s["name"], str(s["tier"]), s["kind"], str(s["source"]),
                          f"[{color.get(st,'white')}]{st}[/]", s["path"])
        console.print(table)
        if dry_run:
            todo = [s["name"] for s in statuses if s["status"] == "needs-download"]
            console.print(f"\n[bold]Would download:[/bold] {todo or 'nothing downloadable'}")
        return

    if check:
        requested = set(artifact or [])
        problems = 0
        checked = 0
        unrecorded: List[str] = []
        for n in names:
            rec = paths.artifact(n) or {}
            expected = expected_checksum(rec)
            if expected is None:
                console.print(f"[yellow]skipped[/] {n}: no checksum recorded")
                unrecorded.append(n)
                continue
            checked += 1
            cp = paths.cache_path(n)
            if not cp.exists():
                console.print(f"[yellow]missing[/] {n}")
                problems += 1
                continue
            algo, _ = expected
            try:
                verify_file(cp, expected)
            except ChecksumError as exc:
                console.print(f"[red]MISMATCH[/] {n}: {exc}")
                problems += 1
            else:
                console.print(f"[green]ok[/] {n} ({algo})")
        console.print(
            f"\nverified {checked - problems} of {len(names)} artifacts: "
            f"{problems} failed, {len(unrecorded)} skipped (no checksum recorded)"
        )
        # Fail the check when it verified nothing (issue #476). Also fail when it
        # skipped an artifact that the user named with --artifact, or whose file is in
        # the cache: a file that nothing can verify must not pass. An artifact with no
        # checksum and no file has nothing to verify, so it only appears in the counts.
        unverifiable = [
            n for n in unrecorded if n in requested or paths.cache_path(n).exists()
        ]
        if not checked:
            reason = ("None of the selected artifacts has a checksum recorded."
                      if names else "No artifact matches the selection.")
            console.print(f"[red]FAIL[/]: nothing was verified. {reason}")
        elif unverifiable:
            console.print(
                "[red]FAIL[/]: no checksum is recorded for an artifact that you named or "
                f"that is in the cache, so it cannot be verified: {', '.join(unverifiable)}"
            )
        raise typer.Exit(1 if (problems or not checked or unverifiable) else 0)

    # actual fetch
    fetched, skipped, failed = [], [], []
    for s in statuses:
        n = s["status"]
        name = s["name"]
        if s["status"] in ("managed-grelu", "in-package", "census-api"):
            skipped.append(f"{name} ({s['status']})")
            continue
        # An artifact with no public source is not a failed download: a tier fetch
        # says how to obtain it and moves on. Naming it with -a is a request for
        # that one artifact, so it still fails loudly below.
        if s["status"] == "unavailable-source" and name not in (artifact or []):
            override = (paths.artifact(name) or {}).get("env_var")
            guidance = (f"Set {override} to the local path." if override else
                        f"Place a local copy at {paths.cache_path(name)}.")
            console.print(f"[yellow]skipped[/] {name}: {s['source_error']} {guidance}")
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
