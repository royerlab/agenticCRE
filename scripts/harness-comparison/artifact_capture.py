"""Preserve explicitly referenced scientific output files from node-local scratch."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import re
import shutil

PATH_KEYS = {'output_csv', 'output_path', 'output_file', 'csv_path', 'csv_paths',
             'trajectory_path', 'fasta_path', 'plot_path'}
MAX_FILE_BYTES = 256 * 1024 * 1024
_NATIVE_SPILL_PATTERNS = (
    re.compile(
        r"^\s*Error: result \(\s*[0-9,]+\s+characters across\s+[0-9,]+\s+lines?\)\s+"
        r"exceeds maximum allowed tokens\.\s+Output has been saved to\s+"
        r"(?P<path>/[^\r\n]+?)\.\r?\nFormat: Plain text\r?\n"
        r"Use offset and limit parameters to read specific portions of the file, search within it "
        r"for specific content, and jq to make structured queries\.\r?\n"
        r"REQUIREMENTS FOR SUMMARIZATION/ANALYSIS/REVIEW:\r?\n.*\s*$",
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r"^\s*<persisted-output>\s*Output too large \([^)]*\)\.\s*"
        r"Full output saved to:\s*([^\s]+).*?Preview \(first [^)]+\):.*?</persisted-output>\s*$",
        re.IGNORECASE | re.DOTALL,
    ),
)


def referenced_paths(value, selected=False):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from referenced_paths(child, key in PATH_KEYS)
    elif isinstance(value, list):
        for child in value:
            yield from referenced_paths(child, selected)
    elif isinstance(value, str):
        if selected and value.startswith('/'):
            yield value
        elif value.startswith(('{', '[')):
            try:
                yield from referenced_paths(json.loads(value))
            except (ValueError, TypeError):
                pass


def _native_spill_paths(value):
    """Yield only paths named by exact native CLI oversized-output wrappers."""
    if isinstance(value, dict):
        for child in value.values():
            yield from _native_spill_paths(child)
    elif isinstance(value, list):
        for child in value:
            yield from _native_spill_paths(child)
    elif isinstance(value, str):
        for pattern in _NATIVE_SPILL_PATTERNS:
            match = pattern.fullmatch(value)
            if match:
                yield match.groupdict().get('path') or match.group(1)
                return
        # Native wrappers sometimes arrive JSON-encoded inside the SDK envelope.
        if value.startswith(('"', '{', '[')):
            try:
                yield from _native_spill_paths(json.loads(value))
            except (ValueError, TypeError):
                pass


def _is_allowed_native_spill(path: Path, home: Path) -> bool:
    allowed = home / '.claude' / 'projects'
    try:
        resolved = path.resolve(strict=False)
        lexical = Path(os.path.abspath(path))
        return (path.is_absolute() and lexical.is_relative_to(allowed.resolve())
                and resolved.is_relative_to(allowed.resolve())
                and 'tool-results' in resolved.parts
                and resolved.parts.index('tool-results') >= len(allowed.resolve().parts))
    except (OSError, ValueError):
        return False


def capture_artifacts(directory: Path, calls) -> dict:
    directory = Path(directory).resolve()
    target = directory / 'captured_artifacts'
    target.mkdir(exist_ok=True)
    index = target / 'manifest.json'
    records = json.loads(index.read_text()) if index.exists() else {}
    roots = [Path('/tmp').resolve()]
    native_spill_roots = [(Path.home() / '.claude' / 'projects').resolve()]
    if os.environ.get('TMPDIR'):
        roots.append(Path(os.environ['TMPDIR']).resolve())
    selected_paths = set(referenced_paths(calls))
    native_spills = set()
    for original in _native_spill_paths(calls):
        candidate = Path(original)
        if _is_allowed_native_spill(candidate, Path.home()):
            native_spills.add(original)
    selected_paths.update(native_spills)
    for original in sorted(selected_paths):
        source = Path(original)
        try:
            resolved = source.resolve()
            if resolved.is_relative_to(directory):
                continue  # Already durable within this attempt.
            is_native_spill = (original in native_spills and
                               any(resolved.is_relative_to(root) for root in native_spill_roots))
            if not any(resolved.is_relative_to(root) for root in roots) and not is_native_spill:
                continue  # Only node-local scientific outputs and exact CLI spills need copying.
            if source.is_symlink() or not source.is_file():
                if records.get(original, {}).get('status') == 'copied':
                    records[original]['source_status'] = 'missing_or_not_regular_file'
                else:
                    records[original] = {'status': 'missing_or_not_regular_file'}
                continue
            size = source.stat().st_size
            if size > MAX_FILE_BYTES:
                records[original] = {'status': 'not_copied_size_limit', 'size_bytes': size}
                continue
            name = hashlib.sha256(original.encode()).hexdigest()[:16] + '_' + source.name
            destination = target / name
            temporary = destination.with_name(destination.name + '.tmp')
            shutil.copyfile(source, temporary)
            digest = hashlib.sha256()
            with temporary.open('rb') as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b''):
                    digest.update(block)
            temporary.replace(destination)
            records[original] = {'status': 'copied', 'original_path': original, 'path': str(destination),
                                 'sha256': digest.hexdigest(), 'size_bytes': destination.stat().st_size}
        except OSError as exc:
            records[original] = {'status': 'capture_error', 'error': type(exc).__name__}
    temporary = index.with_suffix('.tmp')
    temporary.write_text(json.dumps(records, indent=2) + '\n')
    temporary.replace(index)
    return records
