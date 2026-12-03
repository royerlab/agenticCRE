"""Import a forward linear fluorescent reporter and its editable enhancer interval."""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path

from agenticcre.construct.registry import _get_registry

REPORTER_CASSETTE_ENV = "AGENTICCRE_REPORTER_CASSETTE"
CASSETTE_LEDIDI_OBJECTIVE_ENV = "AGENTICCRE_CASSETTE_LEDIDI_OBJECTIVE"
CASSETTE_LEDIDI_SCORES = {
    "simple": "target_mean − background_mean",
    "log_gap": "ln(target_mean + 0.1) − ln(background_mean + 0.1)",
}
MAX_REGULATORY_BP = 2000
MAX_SPACER_BP = 100
_MAX_FILE_BYTES = 16 * 1024 * 1024
_MAX_CONTEXT_BYTES = 32768
_DNA = re.compile("[ACGT]+")
_COMPLEMENT = str.maketrans("ACGT", "TGCA")


def resolve_cassette_ledidi_objective(
    value: str | None, *, enabled: bool = True, ratio_epsilon: float | None = None,
) -> str | None:
    """Choose the objective for this imported reporter session."""
    if not enabled:
        if value is not None or ratio_epsilon is not None:
            raise ValueError("A cassette Ledidi objective requires an imported reporter and the Ledidi optimizer.")
        return None
    if value is None:
        value = "simple"
    if value not in CASSETTE_LEDIDI_SCORES:
        raise ValueError("Choose simple or log_gap for the cassette Ledidi objective.")
    if ratio_epsilon is not None:
        from agenticcre.sdk.tools.decima_tools import LOG_GAP_EPSILON

        if value != "log_gap" or ratio_epsilon != LOG_GAP_EPSILON:
            raise ValueError(f"ratio_epsilon is fixed at {LOG_GAP_EPSILON} for the log_gap objective.")
    return value


def _digest(seq: str) -> str:
    return hashlib.sha256(seq.encode("ascii")).hexdigest()


def _interval(text: str, field: str) -> tuple[int, int]:
    if not isinstance(text, str) or not re.fullmatch(r"[0-9]{1,9}-[0-9]{1,9}", text):
        raise ValueError(f"{field} must be START-END in 1-based inclusive coordinates.")
    start, end = map(int, text.split("-"))
    if not 1 <= start <= end:
        raise ValueError(f"{field} must be a nonempty 1-based inclusive interval.")
    return start, end


@dataclass(frozen=True)
class ReporterCassette:
    sequence: str
    cassette_start: int
    editable_start: int
    editable_end: int
    insertion_site: str
    chromosome: str
    site_position: int
    assembly: str
    promoter_name: str
    promoter_offset: int
    promoter_seq: str
    spacer_bp: int
    fp_name: str
    polya_name: str
    polya_strand: str
    reporter_to_polya_bp: int

    @property
    def element(self) -> str:
        return self.sequence[self.editable_start - self.cassette_start:
                             self.editable_end - self.cassette_start + 1]

    @property
    def fixed_prefix(self) -> str:
        return self.sequence[:self.editable_start - self.cassette_start]

    @property
    def fixed_suffix(self) -> str:
        return self.sequence[self.editable_end - self.cassette_start + 1:self.promoter_offset]

    @property
    def transcript_body(self) -> str:
        return self.sequence[self.promoter_offset + len(self.promoter_seq):]

    @property
    def metadata(self) -> dict:
        """Source coordinates are 1-based inclusive on the untrimmed source record."""
        return {
            "cassette_interval": f"{self.cassette_start}-{self.cassette_start + len(self.sequence) - 1}",
            "editable_interval": f"{self.editable_start}-{self.editable_end}",
            "cassette_bp": len(self.sequence),
            "cassette_sha256": _digest(self.sequence),
            "element_bp": len(self.element),
            "element_sha256": _digest(self.element),
            "fixed_prefix_bp": len(self.fixed_prefix),
            "fixed_suffix_bp": len(self.fixed_suffix),
            "minimal_promoter": self.promoter_name,
            "spacer_bp": self.spacer_bp,
            "fluorescent_protein": self.fp_name,
            "polyadenylation_signal": self.polya_name,
            "polya_strand": self.polya_strand,
            "reporter_to_polya_bp": self.reporter_to_polya_bp,
            "insertion_site": self.insertion_site,
            "chromosome": self.chromosome,
            "site_position": self.site_position,
            "assembly": self.assembly,
        }

    def validate_element(self, sequence: str) -> str:
        size = self.editable_end - self.editable_start + 1
        if not isinstance(sequence, str) or len(sequence) != size or not _DNA.fullmatch(sequence.upper()):
            raise ValueError(f"Expected {size} A/C/G/T bases for the editable interval.")
        return sequence.upper()

    def prediction_args(self, element: str) -> dict[str, str]:
        """Everything upstream of minP is placed together; only element varies."""
        return {
            "element_sequence": self.fixed_prefix + self.validate_element(element) + self.fixed_suffix,
            "minimal_promoter_seq": self.promoter_seq,
            "cargo_seq": self.transcript_body,
        }

    def with_element(self, element: str) -> str:
        return self.fixed_prefix + self.validate_element(element) + self.sequence[
            self.editable_end - self.cassette_start + 1:
        ]

    def to_env(self) -> str:
        return json.dumps({
            "version": 1, "sequence": self.sequence, "cassette_start": self.cassette_start,
            "editable_interval": f"{self.editable_start}-{self.editable_end}", "site": self.insertion_site,
        }, separators=(",", ":"))


def _orientations(dna):
    yield "+", dna
    reverse = dna.translate(_COMPLEMENT)[::-1]
    if reverse != dna:
        yield "-", reverse


def _unique_component(sequence, components, label, *, allow_reverse=False):
    """Locate one registry sequence and reject extra copies on either strand."""
    found = []
    for component in components:
        for strand, dna in _orientations(component.sequence):
            pos = sequence.find(dna)
            if pos < 0:
                continue
            if strand == "-" and not allow_reverse:
                raise ValueError(f"Reverse-oriented {label} in the selected cassette.")
            if sequence.find(dna, pos + 1) >= 0:
                raise ValueError(f"Multiple copies of {label} in the selected cassette.")
            found.append((pos, component, strand))
    if len(found) != 1:
        raise ValueError(f"Expected exactly one registered {label} in the selected cassette.")
    return found[0]


def _validate_cassette(sequence: str, cassette_start: int, editable_interval: str,
                       insertion_site: str) -> ReporterCassette:
    if (not isinstance(sequence, str) or len(sequence) > _MAX_CONTEXT_BYTES
            or not _DNA.fullmatch(sequence)):
        raise ValueError("Reporter cassette must be an unambiguous A/C/G/T sequence.")
    if type(cassette_start) is not int or not 1 <= cassette_start <= _MAX_FILE_BYTES:
        raise ValueError("Invalid cassette start coordinate.")
    start, end = _interval(editable_interval, "Editable interval")
    if not cassette_start <= start <= end < cassette_start + len(sequence):
        raise ValueError("Editable interval must be inside the selected cassette.")

    reg = _get_registry()
    if not isinstance(insertion_site, str) or insertion_site not in reg.list_insertion_sites():
        raise ValueError("Choose a registered zebrafish insertion site.")
    site = reg.get_insertion_site(insertion_site)
    if site.species != "zebrafish" or site.assembly != "GRCz11":
        raise ValueError("Decima requires a registered zebrafish GRCz11 insertion site.")

    promoter_offset, promoter, _ = _unique_component(
        sequence, (reg.get_minimal_promoter(name) for name in reg.list_minimal_promoters()),
        "minimal promoter",
    )
    if end >= cassette_start + promoter_offset:
        raise ValueError("Editable interval must lie entirely upstream of the minimal promoter.")
    if promoter_offset > MAX_REGULATORY_BP:
        raise ValueError(f"Select a linear cassette with at most {MAX_REGULATORY_BP} upstream regulatory bases.")

    # Require one complete reporter and polyA in the selected cassette. An FP or
    # polyA repeated in a regulatory flank makes the single-reporter map ambiguous.
    polya = reg.get_utr("SV40_polyA")
    polya_offset, _, polya_strand = _unique_component(sequence, [polya], "SV40_polyA", allow_reverse=True)
    if polya_offset + len(polya.sequence) != len(sequence):
        raise ValueError("The linear cassette must end with the registered SV40_polyA.")
    fp_offset, fp, _ = _unique_component(
        sequence, (reg.get_fp(name) for name in reg.list_fps()), "fluorescent reporter"
    )
    reporter_to_polya_bp = polya_offset - fp_offset - len(fp.sequence)
    if not 0 <= reporter_to_polya_bp <= MAX_SPACER_BP:
        raise ValueError(f"Expected 0–{MAX_SPACER_BP} linker bases between reporter and SV40_polyA.")
    spacer_bp = fp_offset - promoter_offset - len(promoter.sequence)
    if not 0 <= spacer_bp <= MAX_SPACER_BP:
        raise ValueError(f"Expected 0–{MAX_SPACER_BP} spacer bases between minimal promoter and reporter.")

    return ReporterCassette(sequence, cassette_start, start, end, insertion_site,
                           site.chromosome, site.position, site.assembly, promoter.name,
                           promoter_offset, promoter.sequence, spacer_bp, fp.name, polya.name,
                           polya_strand, reporter_to_polya_bp)


@dataclass(frozen=True)
class ReporterRecord:
    sequence: str
    circular: bool = False
    # Source-map annotations that identify coding DNA or a replication origin.
    # Only their coordinates are retained, never user-written feature labels.
    protected_intervals: tuple[tuple[int, int], ...] = ()


def _read_genbank(data: bytes) -> ReporterRecord:
    try:
        from Bio import SeqIO
    except ImportError as exc:
        raise ValueError("Install biopython to read a GenBank reporter map, or supply a FASTA.") from exc
    if data.splitlines()[-1].strip() != b"//":
        raise ValueError("Reporter map must contain a single complete GenBank record.")
    try:
        record = SeqIO.read(io.StringIO(data.decode("utf-8")), "genbank")
        sequence = str(record.seq).upper()
    except ValueError as exc:
        raise ValueError("Reporter map must contain a single complete GenBank record.") from exc
    size = re.search(rb"\s(\d+)\s+bp\b", data.splitlines()[0])
    if size and int(size.group(1)) != len(sequence):
        raise ValueError("GenBank LOCUS length differs from the supplied sequence length.")
    if "DNA" not in record.annotations.get("molecule_type", "").upper():
        raise ValueError("GenBank reporter map must describe a DNA molecule.")
    intervals = []
    for feature in record.features:
        if feature.type in {"CDS", "rep_origin"} and feature.location is not None:
            for part in feature.location.parts:
                # Accessory plasmid annotations may refer to another record or
                # span an undeclared origin. Only well-defined local coordinates
                # identify a protected interval within the submitted sequence.
                if (not part.ref and not part.ref_db and isinstance(part.start, int)
                        and isinstance(part.end, int)):
                    intervals.append((int(part.start) + 1, int(part.end)))
    return ReporterRecord(sequence, record.annotations.get("topology") == "circular", tuple(intervals))


def read_reporter_record(path: Path | str) -> ReporterRecord:
    """Read the sequence and topology from a single local FASTA or GenBank record."""
    path = Path(path)
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError("Reporter map must be a regular file.")
    with path.open("rb") as stream:
        data = stream.read(_MAX_FILE_BYTES + 1)
    if len(data) > _MAX_FILE_BYTES:
        raise ValueError("Reporter map exceeds 16 MiB.")
    data = data.strip()
    if data.startswith(b"LOCUS "):
        record = _read_genbank(data)
    else:
        lines = [line.strip() for line in data.splitlines() if line.strip()]
        if not lines or not lines[0].startswith(b">") or not lines[0][1:].strip():
            raise ValueError("Reporter map requires one named FASTA or GenBank record.")
        if any(line.startswith(b">") for line in lines[1:]):
            raise ValueError("Reporter FASTA must contain a single record.")
        record = ReporterRecord(b"".join(lines[1:]).decode("ascii").upper())
    if not _DNA.fullmatch(record.sequence):
        raise ValueError("Reporter map requires an unambiguous A/C/G/T sequence.")
    return record


def reporter_landmarks(record: ReporterRecord) -> list[tuple[str, int, int]]:
    """Exact hits in map order, up to 30 per part and modeled strand."""
    registry = _get_registry()
    parts = [registry.get_minimal_promoter(name) for name in registry.list_minimal_promoters()]
    parts.extend(registry.get_fp(name) for name in registry.list_fps())
    parts.append(registry.get_utr("SV40_polyA"))
    hits = []
    for part in parts:
        orientations = _orientations(part.sequence) if part.name == "SV40_polyA" else [("+", part.sequence)]
        for strand, dna in orientations:
            offset = 0
            name = part.name if strand == "+" else f"{part.name} (-)"
            for _ in range(30):
                pos = record.sequence.find(dna, offset)
                if pos < 0:
                    break
                hits.append((name, pos + 1, pos + len(dna)))
                offset = pos + 1
    return sorted(hits, key=lambda hit: (hit[1], hit[2], hit[0]))


def parse_reporter_cassette(record: ReporterRecord, editable_interval: str, insertion_site: str,
                            *, cassette_interval: str | None = None) -> ReporterCassette:
    """Extract one forward non-wrapping cassette; all input coordinates are record-relative."""
    if record.circular and cassette_interval is None:
        raise ValueError("Circular GenBank maps require an explicit non-wrapping cassette interval.")
    start, end = (1, len(record.sequence)) if cassette_interval is None else _interval(
        cassette_interval, "Cassette interval"
    )
    if end > len(record.sequence):
        raise ValueError("Cassette interval extends beyond the source record.")
    cassette = _validate_cassette(record.sequence[start - 1:end], start, editable_interval, insertion_site)
    upstream_end = start + cassette.promoter_offset - 1
    if any(start <= right and left <= upstream_end for left, right in record.protected_intervals):
        raise ValueError("The selected regulatory region overlaps an annotated CDS or replication origin.")
    return cassette


def load_reporter_cassette(path: Path | str, editable_interval: str, insertion_site: str,
                           *, cassette_interval: str | None = None) -> ReporterCassette:
    return parse_reporter_cassette(read_reporter_record(path), editable_interval, insertion_site,
                                  cassette_interval=cassette_interval)


def reporter_cassette_from_env(context: str | None = None) -> ReporterCassette | None:
    """Revalidate run context on the worker. Serialized input never refers to files."""
    env = os.environ.get(REPORTER_CASSETTE_ENV) or None
    if env is not None and context is not None and context != env:
        raise ValueError("Worker reporter cassette differs from the submitted run context.")
    context = env if context is None else context
    if context is None:
        return None
    if not isinstance(context, str) or len(context) > _MAX_CONTEXT_BYTES:
        raise ValueError("Invalid reporter cassette run context.")
    fields = json.loads(context)
    if (not isinstance(fields, dict)
            or set(fields) != {"version", "sequence", "cassette_start", "editable_interval", "site"}
            or type(fields["version"]) is not int or fields["version"] != 1):
        raise ValueError("Invalid reporter cassette run context.")
    return _validate_cassette(fields["sequence"], fields["cassette_start"],
                              fields["editable_interval"], fields["site"])
