"""
Motif database resolution for the motif_scan module.

Supports three named databases:

  * ``jaspar_consensus``      — bundled with grelu (~182 motifs, vertebrate consensus,
                                small + curated; default)
  * ``jaspar2026_vertebrates`` — full JASPAR 2026 CORE Vertebrates (~1019 motifs,
                                fetched on demand via pyjaspar, cached as MEME)
  * ``hocomoco_v13``          — bundled with grelu (~1611 motifs, comprehensive)

The bundled JASPAR consensus is intentionally the default: it is small, fast, and
matches what most published Decima/CRE benchmarks have used. Users who want
higher coverage can opt in to JASPAR 2026 vertebrates or HOCOMOCO v13.

If the user passes ``--motifs /path/to/file.meme`` we use that path verbatim and
skip resolution.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Optional, Tuple

# Cache directory for pyjaspar-derived MEME files.
# Honors XDG_CACHE_HOME, defaults to ~/.cache/agenticcre/motifs/
_CACHE_DIR = Path(
    os.environ.get("XDG_CACHE_HOME", str(Path.home() / ".cache"))
) / "agenticcre" / "motifs"


# Preference order when no name is given. JASPAR consensus first per project decision.
DEFAULT_PREFERENCE = (
    "jaspar_consensus",
    "jaspar2026_vertebrates",
    "hocomoco_v13",
)


SUPPORTED_DBS = (
    "jaspar_consensus",
    "jaspar2026_vertebrates",
    "jaspar2024_vertebrates",
    "hocomoco_v13",
    "hocomoco_v12",
)


def _grelu_meme_dir() -> Path:
    import grelu

    return Path(grelu.__file__).parent / "resources" / "meme"


def _bundled_path(filename: str) -> Optional[Path]:
    p = _grelu_meme_dir() / filename
    return p if p.exists() else None


def _count_motifs(meme_path: Path) -> int:
    """Count MOTIF records in a MEME file."""
    n = 0
    with open(meme_path) as f:
        for line in f:
            if line.startswith("MOTIF"):
                n += 1
    return n


def _resolve_jaspar_pyjaspar(release: str, tax_group: str = "vertebrates") -> Path:
    """Fetch motifs from pyjaspar and write a cached MEME file.

    Returns the cached path. Subsequent calls reuse the cache.
    """
    cache_path = _CACHE_DIR / f"{release.lower()}_{tax_group}.meme"
    if cache_path.exists():
        return cache_path

    try:
        from pyjaspar import jaspardb
    except ImportError as e:
        raise RuntimeError(
            f"pyjaspar is required to fetch {release} {tax_group} but is not installed. "
            f"Install with: pip install pyjaspar"
        ) from e

    print(
        f"Fetching {release} CORE {tax_group} via pyjaspar (one-time, cached)...",
        file=sys.stderr,
    )
    jdb = jaspardb(release=release)
    motifs = jdb.fetch_motifs(collection=["CORE"], tax_group=[tax_group])
    if not motifs:
        raise RuntimeError(f"pyjaspar returned 0 motifs for {release} {tax_group}")

    _CACHE_DIR.mkdir(parents=True, exist_ok=True)
    _write_meme(motifs, cache_path)
    print(
        f"Cached {len(motifs)} motifs at {cache_path}",
        file=sys.stderr,
    )
    return cache_path


def _write_meme(motifs, output_path: Path) -> None:
    """Write a list of BioPython JASPAR motif objects to MEME minimal format.

    MEME format spec: https://meme-suite.org/meme/doc/meme-format.html
    """
    with open(output_path, "w") as f:
        f.write("MEME version 4\n\n")
        f.write("ALPHABET= ACGT\n\n")
        f.write("strands: + -\n\n")
        f.write("Background letter frequencies (from uniform background):\n")
        f.write("A 0.25 C 0.25 G 0.25 T 0.25\n\n")

        for motif in motifs:
            counts = motif.counts  # dict-like: counts['A'], counts['C'], counts['G'], counts['T']
            length = motif.length
            # Position-specific probability matrix from counts
            f.write(f"MOTIF {motif.matrix_id} {motif.name}\n")
            # nsites = total counts at any position (JASPAR PFMs are normalized so this is constant)
            nsites = sum(counts[base][0] for base in "ACGT")
            f.write(
                f"letter-probability matrix: alength= 4 w= {length} "
                f"nsites= {int(nsites)} E= 0\n"
            )
            for i in range(length):
                col_total = sum(counts[base][i] for base in "ACGT") or 1
                probs = [counts[base][i] / col_total for base in "ACGT"]
                f.write("  " + "  ".join(f"{p:.6f}" for p in probs) + "\n")
            f.write("\n")


def resolve_motif_db(
    name: Optional[str] = None,
    explicit_path: Optional[str] = None,
) -> Tuple[Path, str, int]:
    """Resolve a motif database name to a MEME file path.

    Parameters
    ----------
    name :
        One of ``SUPPORTED_DBS``, or None to use the default preference order.
    explicit_path :
        If set, returned verbatim — caller passed ``--motifs /path/to.meme``.

    Returns
    -------
    (meme_path, db_name, n_motifs)
    """
    if explicit_path:
        p = Path(explicit_path)
        if not p.exists():
            raise FileNotFoundError(f"Motif database not found: {p}")
        return p, f"custom:{p.name}", _count_motifs(p)

    if name is None:
        # Walk the default preference order, return the first that resolves.
        last_err: Optional[Exception] = None
        for candidate in DEFAULT_PREFERENCE:
            try:
                return resolve_motif_db(name=candidate)
            except Exception as e:  # noqa: BLE001
                last_err = e
                print(
                    f"  - {candidate} unavailable ({type(e).__name__}: {e}); trying next",
                    file=sys.stderr,
                )
        raise RuntimeError(
            f"None of the default motif DBs are available: {DEFAULT_PREFERENCE}. "
            f"Last error: {last_err}"
        )

    if name == "jaspar_consensus":
        p = _bundled_path("jaspar_2024_consensus.meme")
        if p is None:
            raise FileNotFoundError(
                "JASPAR consensus MEME file not bundled with this grelu install"
            )
        return p, "jaspar_consensus", _count_motifs(p)

    if name == "jaspar2026_vertebrates":
        p = _resolve_jaspar_pyjaspar("JASPAR2026", "vertebrates")
        return p, "jaspar2026_vertebrates", _count_motifs(p)

    if name == "jaspar2024_vertebrates":
        p = _resolve_jaspar_pyjaspar("JASPAR2024", "vertebrates")
        return p, "jaspar2024_vertebrates", _count_motifs(p)

    if name == "hocomoco_v13":
        p = _bundled_path("H13CORE_meme_format.meme")
        if p is None:
            raise FileNotFoundError(
                "HOCOMOCO v13 MEME file not bundled with this grelu install"
            )
        return p, "hocomoco_v13", _count_motifs(p)

    if name == "hocomoco_v12":
        p = _bundled_path("H12CORE_meme_format.meme")
        if p is None:
            raise FileNotFoundError(
                "HOCOMOCO v12 MEME file not bundled with this grelu install"
            )
        return p, "hocomoco_v12", _count_motifs(p)

    raise ValueError(
        f"Unknown motif DB: {name!r}. Supported: {SUPPORTED_DBS}"
    )


def list_available() -> list[dict]:
    """Probe each supported DB and report which resolve cleanly."""
    out = []
    for name in SUPPORTED_DBS:
        try:
            path, resolved_name, n = resolve_motif_db(name=name)
            out.append({"name": name, "available": True, "n_motifs": n, "path": str(path)})
        except Exception as e:  # noqa: BLE001
            out.append({"name": name, "available": False, "error": str(e), "path": None})
    return out


if __name__ == "__main__":
    # Quick CLI smoke test: print availability of each DB
    print("Motif database availability:")
    print("-" * 70)
    for entry in list_available():
        if entry["available"]:
            print(f"  [OK]  {entry['name']:<25s} {entry['n_motifs']:>5d} motifs   {entry['path']}")
        else:
            print(f"  [--]  {entry['name']:<25s} unavailable: {entry['error']}")
