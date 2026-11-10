"""Create/verify deterministic exact-byte evidence using a reviewed inventory.

No discovery walk, redaction, network, scientific inference or credential output.
The bounded rule-based scan is not a guarantee against arbitrary encoded secrets.
"""
from __future__ import annotations

import argparse
import ast
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import tarfile


PREFIX = "analysis/reproducibility-study/outputs/"
MANIFEST = "EVIDENCE_MANIFEST.json"
ARCHIVE = "bounded_replay_evidence.tar.gz"
MAX_FILE_BYTES = 8 * 1024 * 1024
MAX_RAW_BYTES = 64 * 1024 * 1024
MAX_ARCHIVE_BYTES = 25 * 1024 * 1024
MAX_FILES = 2000
FORMAT = "bounded-exact-evidence-v1"
PATTERNS = {
    "anthropic_key": r"\bsk-ant-[A-Za-z0-9_-]{12,}",
    "openai_key": r"\bsk-(?:(?:proj|svcacct)-)?[A-Za-z0-9_-]{20,}",
    "github_token": r"\b(?:gh[pousr]_|github_pat_)[A-Za-z0-9_]{16,}",
    "huggingface_token": r"\bhf_[A-Za-z0-9]{16,}",
    "google_api_key": r"\bAIza[0-9A-Za-z_-]{30,}",
    "gitlab_token": r"\bglpat-[A-Za-z0-9_-]{16,}",
    "slack_token": r"\bxox[baprs]-[A-Za-z0-9-]{16,}",
    "aws_access_key": r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b",
    "private_key": r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----",
    "authorization_value": r"(?i)\b(?:Bearer|Basic)\s+[A-Za-z0-9._~+/=-]{8,}",
    "credential_url": r"(?i)\b[a-z][a-z0-9+.-]*://[^\s/@:]+:[^\s/@]+@",
    "credential_assignment": r"(?i)(?<![\w\"'])\b(?:[A-Z0-9_]*API_KEY|[A-Z0-9_]*SECRET(?:_KEY)?|[A-Z0-9_]*PASSWORD|[A-Z0-9_]*PASSWD|[A-Z0-9_]*ACCESS_TOKEN|[A-Z0-9_]*REFRESH_TOKEN|[A-Z0-9_]*CLIENT_SECRET|[A-Z0-9_]*PRIVATE_KEY|GITHUB_TOKEN|AWS_SECRET_ACCESS_KEY)\s*[=:]\s*[\"']?([^\s\"',;}]+)",
}
COMPILED = {name: re.compile(pattern) for name, pattern in PATTERNS.items()}
ENV_NAMES = re.compile(r"(?i)(?:^|_)(?:TOKEN|PASSWORD|PASSWD|SECRET|API_KEY|AUTHORIZATION|CREDENTIALS?|PRIVATE_KEY|ACCESS_KEY(?:_ID)?)$")
ENV_CONTROLS = re.compile(r"(?i)(?:^|_)(?:DISABLE[D]?|ENABLE[D]?|USE|COUNT|COUNTS|MAX|MIN|LIMIT|TIMEOUT|PARALLELISM|LENGTH)(?:_|$)")
KEYS = {"apikey", "anthropicapikey", "openaiapikey", "githubtoken", "hftoken", "accesstoken", "refreshtoken",
        "clientsecret", "password", "passwd", "secret", "secretkey", "privatekey", "authorization",
        "token", "awsaccesskeyid", "awssecretaccesskey", "awssessiontoken", "credentials"}
KEY_SUFFIXES = ("apikey", "password", "passwd", "accesstoken", "refreshtoken", "sessiontoken", "authtoken",
                "clientsecret", "privatekey", "secretkey", "accesskey", "accesskeyid", "authorization")
EMPTY = {"", "<redacted>", "[redacted]", "redacted", "<unset>", "[unset]"}
STATUS = {"present", "absent", "missing", "unset", "not_set", "disabled", "unavailable"}
SCAN_POLICY = {
    "version": "bounded-credential-scan-v2", "coverage": "Bounded rule-based checks, not a guarantee against arbitrary encoded secrets",
    "rules": sorted(PATTERNS) + ["current_environment_secret", "json_credential_field", "non_utf8", "scan_depth_limit"],
    "json": "JSON/JSONL plus recursively decoded string leaves; duplicate keys retained for scanning",
    "python": "No file bypass: only AST-proven annotations, empty/None values and environment lookups with no nonempty default are exempt from assignment regex; literal credentials remain scanned",
    "yaml": "Line-style credential fields include quoted keys; only explicit null/false/empty/redacted markers or scoped credential_status markers are exempt",
    "environment": "Current values of credential/token/password/key-suffixed environment names compared locally, excluding control/count flags; names, values, counts and digests never recorded",
    "placeholders": "Empty/null/false and exact redacted/unset markers allowed; present/absent/missing/unset/not_set/disabled/unavailable allowed only under credential_status or credentials_status",
    "on_finding": "Stop entire package; path and rule only; no redaction",
}


class PackagingError(ValueError):
    pass


def fail(path, rule):
    raise PackagingError(f"{path}: {rule}") from None


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n").encode("utf-8")


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            fail("<metadata>", "duplicate_json_key")
        result[key] = value
    return result


def parse_metadata(data):
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=unique)
    except (UnicodeDecodeError, ValueError, RecursionError):
        fail("<metadata>", "invalid_json_metadata")


def env_secrets():
    # No names/values/digests leave this process or enter package metadata.
    return tuple(value for name, value in os.environ.items()
                 if ENV_NAMES.search(name) and not ENV_CONTROLS.search(name)
                 and value and value.strip().lower() not in EMPTY | STATUS)


class Pairs(list):
    """Preserve duplicate JSON keys so an overwritten credential cannot hide."""


def _credential_name(name):
    normalized = re.sub(r"[^a-z0-9]", "", name.lower())
    return normalized in KEYS or normalized.endswith(KEY_SUFFIXES)


def _python_syntax_spans(text, path):
    """Prove a narrow set of source expressions contain no credential value."""
    if not path.endswith(".py"):
        return []
    try:
        tree = ast.parse(text)
    except (SyntaxError, RecursionError):
        return []
    lines = text.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    def offset(line, column):
        return offsets[line - 1] + len(lines[line - 1].encode("utf-8")[:column].decode("utf-8"))
    def span(node):
        return (offset(node.lineno, node.col_offset), offset(node.end_lineno, node.end_col_offset))
    def empty(node):
        return isinstance(node, ast.Constant) and (node.value is None or node.value is False or node.value == "")
    def environ(node):
        return isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "os" and node.attr == "environ"
    def env_name(node):
        return isinstance(node, ast.Constant) and type(node.value) is str and bool(ENV_NAMES.search(node.value))
    def safe(node):
        if node is None or empty(node):
            return True
        if isinstance(node, ast.Subscript) and environ(node.value) and env_name(node.slice):
            return True
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            return False
        getter = ((isinstance(node.func.value, ast.Name) and node.func.value.id == "os" and node.func.attr == "getenv")
                  or (environ(node.func.value) and node.func.attr == "get"))
        return (getter and 1 <= len(node.args) <= 2 and env_name(node.args[0])
                and all(empty(arg) for arg in node.args[1:])
                and all(keyword.arg == "default" and empty(keyword.value) for keyword in node.keywords))
    spans = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and safe(node.value):
            spans.append(span(node))
        if isinstance(node, ast.arg) and node.annotation is not None:
            spans.append(span(node))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            positional = node.args.posonlyargs + node.args.args
            paired = list(zip(positional[-len(node.args.defaults):], node.args.defaults)) if node.args.defaults else []
            paired += list(zip(node.args.kwonlyargs, node.args.kw_defaults))
            for argument, default in paired:
                if _credential_name(argument.arg) and not safe(default):
                    fail(path, "python_credential_default")
        if isinstance(node, ast.Dict):
            for key, value in zip(node.keys, node.values):
                if isinstance(key, ast.Constant) and type(key.value) is str and _credential_name(key.value) and not safe(value):
                    fail(path, "python_credential_literal")
    return spans


def _yaml_syntax_spans(text, path):
    """Narrow line-style YAML checks; never evaluate tags, aliases or code."""
    if not path.endswith((".yaml", ".yml")):
        return []
    pattern = re.compile(r'''^( *)(?:-\s+)?("(?:[^"\\]|\\.)*"|'(?:[^']|'')*'|[A-Za-z_][A-Za-z0-9_-]*)\s*:\s*(.*)$''')
    parents, spans, offset = [], [], 0
    def scalar(value):
        value = value.strip()
        if value.startswith('"'):
            try:
                decoded, end = json.JSONDecoder().raw_decode(value)
                return decoded if type(decoded) is str and not value[end:].strip().lstrip("#").strip() else value
            except ValueError:
                return value
        if value.startswith("'") and value.endswith("'"):
            return value[1:-1].replace("''", "'")
        return value.split(" #", 1)[0].strip()
    for line in text.splitlines(keepends=True):
        match = pattern.match(line.rstrip("\r\n"))
        if match:
            indent, key, raw_value = len(match.group(1)), scalar(match.group(2)), match.group(3)
            normalized = re.sub(r"[^a-z0-9]", "", key.lower())
            while parents and parents[-1][0] >= indent:
                parents.pop()
            parent = parents[-1][1] if parents else ""
            value = scalar(raw_value)
            if _credential_name(key):
                blank = value.lower() in EMPTY or raw_value.strip().lower() in {"null", "~", "false"}
                status = parent in {"credentialstatus", "credentialsstatus"} and value.lower() in STATUS
                if not blank and not status:
                    fail(path, "yaml_credential_field")
                spans.append((offset, offset + len(line)))
            if not raw_value.strip():
                parents.append((indent, normalized))
        offset += len(line)
    return spans


def _text_scan(text, path, secrets):
    syntax_spans = _python_syntax_spans(text, path) + _yaml_syntax_spans(text, path)
    for secret in secrets:
        if secret in text:
            fail(path, "current_environment_secret")
    for name, pattern in COMPILED.items():
        for match in pattern.finditer(text):
            if name == "credential_assignment" and any(start <= match.start() < end for start, end in syntax_spans):
                continue
            if name == "credential_assignment" and match.group(1).lower() in EMPTY:
                continue
            fail(path, name)


def scan(data, path, secrets, *, json_required=False, jsonl=False):
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        fail(path, "non_utf8")
    _text_scan(text, path, secrets)
    documents = text.splitlines() if jsonl else [text]
    for document in documents:
        if not document.strip():
            continue
        try:
            value = json.loads(document, object_pairs_hook=Pairs)
        except (ValueError, RecursionError):
            if json_required or jsonl:
                fail(path, "invalid_or_deep_json")
            continue
        stack = [(value, 0, "", 0)]
        while stack:
            node, depth, parent, decoded = stack.pop()
            if depth > 64 or decoded > 12:
                fail(path, "scan_depth_limit")
            if isinstance(node, Pairs):
                for key, item in node:
                    _text_scan(key, path, secrets)
                    normalized = re.sub(r"[^a-z0-9]", "", key.lower())
                    if _credential_name(key):
                        blank = item is None or item is False or (type(item) is str and item.strip().lower() in EMPTY)
                        status = parent in {"credentialstatus", "credentialsstatus"} and type(item) is str and item.lower() in STATUS
                        if not blank and not status:
                            fail(path, "json_credential_field")
                    stack.append((item, depth + 1, normalized, decoded))
            elif type(node) is list:
                stack.extend((item, depth + 1, parent, decoded) for item in node)
            elif type(node) is str:
                _text_scan(node, path, secrets)
                try:
                    nested = json.loads(node, object_pairs_hook=Pairs)
                except (ValueError, RecursionError):
                    continue
                if nested != node:
                    stack.append((nested, depth + 1, parent, decoded + 1))


def safe_name(name):
    if (type(name) is not str or not name or "\\" in name or "\x00" in name
            or name.startswith("/") or any(part in {"", ".", ".."} for part in name.split("/"))
            or any(ord(char) < 32 or ord(char) == 127 for char in name)):
        fail("<inventory-member>", "unsafe_path")
    try:
        name.encode("utf-8")
    except UnicodeEncodeError:
        fail("<inventory-member>", "non_utf8_path")
    if not name.startswith(PREFIX) or str(PurePosixPath(name)) != name:
        fail("<inventory-member>", "outside_inventory_scope")
    return name


def validate_inventory(value, secrets):
    if (type(value) is not dict or set(value) != {"schema_version", "files", "exclusions"}
            or type(value["schema_version"]) is not int or value["schema_version"] != 1
            or type(value["files"]) is not list or not 1 <= len(value["files"]) <= MAX_FILES
            or type(value["exclusions"]) is not list):
        fail("<inventory>", "invalid_inventory_schema")
    seen = set()
    for entry in value["files"]:
        if type(entry) is not dict or set(entry) != {"path", "sha256", "size"}:
            fail("<inventory>", "invalid_file_entry")
        name = safe_name(entry["path"])
        scan(name.encode("utf-8"), "<member-name>", secrets)
        if name in seen:
            fail(name, "duplicate_path")
        seen.add(name)
        if (type(entry["sha256"]) is not str or not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"])
                or type(entry["size"]) is not int or entry["size"] < 0):
            fail(name, "invalid_file_hash_or_size")
    scan(canonical(value), "<inventory>", secrets, json_required=True)
    if sum(entry["size"] for entry in value["files"]) > MAX_RAW_BYTES:
        fail("<inventory>", "raw_size_limit")
    return {"schema_version": 1, "files": sorted(value["files"], key=lambda row: row["path"]), "exclusions": value["exclusions"]}


def _root_fd(root):
    path = Path(root).absolute()
    cursor = Path(path.anchor)
    for component in path.parts[1:]:
        cursor = cursor / component
        try:
            if stat.S_ISLNK(cursor.lstat().st_mode):
                fail("<root>", "symlink_root_ancestor")
        except OSError:
            fail("<root>", "missing_root")
    try:
        return os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError:
        fail("<root>", "unsafe_root")


def _read_at(root_fd, entry, max_file_bytes):
    name = entry["path"]
    if entry["size"] > max_file_bytes:
        fail(name, "file_size_limit")
    parent, fd = os.dup(root_fd), None
    try:
        for part in name.split("/")[:-1]:
            next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            os.close(parent)
            parent = next_fd
        fd = os.open(name.split("/")[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode):
            fail(name, "nonregular_file")
        if before.st_size != entry["size"] or before.st_size > max_file_bytes:
            fail(name, "size_changed_or_limit")
        with os.fdopen(fd, "rb") as stream:
            fd = None
            data = stream.read(max_file_bytes + 1)
            after = os.fstat(stream.fileno())
        if (before.st_size, before.st_mtime_ns, before.st_ctime_ns, before.st_ino) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns, after.st_ino):
            fail(name, "input_changed_during_read")
        if len(data) != entry["size"] or sha(data) != entry["sha256"]:
            fail(name, "size_or_hash_changed")
        return data
    except OSError:
        fail(name, "missing_symlink_or_unreadable_input")
    finally:
        if fd is not None:
            os.close(fd)
        os.close(parent)


def build_archive(files, manifest):
    members = dict(files, **{MANIFEST: canonical(manifest)})
    stream = io.BytesIO()
    try:
        with gzip.GzipFile(fileobj=stream, mode="wb", filename="", mtime=0, compresslevel=9) as zipped:
            with tarfile.open(fileobj=zipped, mode="w", format=tarfile.USTAR_FORMAT) as archive:
                for name in sorted(members):
                    payload = members[name]
                    info = tarfile.TarInfo(name)
                    info.size, info.mode, info.mtime = len(payload), 0o644, 0
                    info.uid = info.gid = 0
                    info.uname = info.gname = ""
                    archive.addfile(info, io.BytesIO(payload))
    except (ValueError, UnicodeError):
        fail("<archive>", "unsupported_tar_member_name")
    return stream.getvalue()


def verify_bytes(archive_bytes, *, expected_sha256=None, expected_files=None, secrets=None):
    secrets = env_secrets() if secrets is None else secrets
    if len(archive_bytes) > MAX_ARCHIVE_BYTES:
        fail("<archive>", "archive_size_limit")
    if expected_sha256 is not None and sha(archive_bytes) != expected_sha256:
        fail("<archive>", "compressed_hash_mismatch")
    if len(archive_bytes) < 10 or archive_bytes[:4] != b"\x1f\x8b\x08\x00" or archive_bytes[4:8] != b"\x00" * 4:
        fail("<archive>", "noncanonical_gzip_header")
    limit = MAX_RAW_BYTES + MAX_FILES * 1024 + MAX_FILE_BYTES
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(archive_bytes), mode="rb") as zipped:
            raw = zipped.read(limit + 1)
        if len(raw) > limit:
            fail("<archive>", "decompressed_size_limit")
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as archive:
            members = []
            for member in archive:
                members.append(member)
                if len(members) > MAX_FILES + 1:
                    fail("<archive>", "member_count_limit")
            names = [member.name for member in members]
            if len(names) > MAX_FILES + 1 or names != sorted(set(names)) or MANIFEST not in names:
                fail("<archive>", "duplicate_unsorted_or_missing_members")
            payloads = {}
            for member in members:
                if member.name != MANIFEST:
                    safe_name(member.name)
                scan(member.name.encode("utf-8"), "<member-name>", secrets)
                if (not member.isfile() or member.type != tarfile.REGTYPE or member.linkname or member.pax_headers
                        or member.mode != 0o644 or member.mtime != 0 or member.uid != 0 or member.gid != 0
                        or member.uname or member.gname or member.size > MAX_FILE_BYTES):
                    fail(member.name, "unsafe_member_type_metadata_or_size")
                payloads[member.name] = archive.extractfile(member).read()
    except (OSError, EOFError, tarfile.TarError):
        fail("<archive>", "invalid_archive")
    manifest = parse_metadata(payloads.pop(MANIFEST))
    if (type(manifest) is not dict or type(manifest.get("schema_version")) is not int
            or manifest["schema_version"] != 1 or manifest.get("format") != FORMAT):
        fail("<manifest>", "unknown_archive_format")
    inventory = validate_inventory({"schema_version": 1, "files": manifest.get("files"), "exclusions": manifest.get("exclusions")}, secrets)
    if set(payloads) != {entry["path"] for entry in inventory["files"]}:
        fail("<archive>", "member_inventory_mismatch")
    for entry in inventory["files"]:
        name, payload = entry["path"], payloads[entry["path"]]
        if len(payload) != entry["size"] or sha(payload) != entry["sha256"]:
            fail(name, "member_hash_or_size_mismatch")
        scan(payload, name, secrets, json_required=name.endswith(".json"), jsonl=name.endswith(".jsonl"))
    scan(canonical(manifest), "<manifest>", secrets, json_required=True)
    if expected_files is not None and payloads != expected_files:
        fail("<archive>", "source_byte_roundtrip_mismatch")
    if archive_bytes != build_archive(payloads, manifest):
        fail("<archive>", "noncanonical_bytes_or_extra_data")
    return manifest


def package(root, inventory_path, output_directory, *, max_file_bytes=MAX_FILE_BYTES):
    secrets = env_secrets()
    inventory_bytes = bounded_read(inventory_path, MAX_FILE_BYTES, "<inventory>")
    scan(inventory_bytes, "<inventory>", secrets, json_required=True)
    inventory = validate_inventory(parse_metadata(inventory_bytes), secrets)
    if sum(entry["size"] for entry in inventory["files"]) > MAX_RAW_BYTES:
        fail("<inventory>", "raw_size_limit")
    files, root_fd = {}, _root_fd(root)
    try:
        for entry in inventory["files"]:
            payload = _read_at(root_fd, entry, max_file_bytes)
            scan(payload, entry["path"], secrets, json_required=entry["path"].endswith(".json"), jsonl=entry["path"].endswith(".jsonl"))
            files[entry["path"]] = payload
    finally:
        os.close(root_fd)
    manifest = {"schema_version": 1, "format": FORMAT, "inventory_sha256": sha(inventory_bytes),
                "packer_sha256": sha(Path(__file__).read_bytes()), "files": inventory["files"],
                "exclusions": inventory["exclusions"], "scan_policy": SCAN_POLICY, "scan_performed": True,
                "bytes_policy": "Exact reviewed input bytes; no redaction, recomputation or derived raw data",
                "compression": "gzip filename empty, mtime=0; sorted USTAR, uid/gid/mtime=0, uname/gname empty, mode=0644"}
    scan(canonical(manifest), "<manifest>", secrets, json_required=True)
    archive_bytes = build_archive(files, manifest)
    verify_bytes(archive_bytes, expected_files=files, secrets=secrets)
    receipt = {"schema_version": 1, "format": FORMAT, "archive": ARCHIVE,
               "archive_sha256": sha(archive_bytes), "archive_size": len(archive_bytes),
               "raw_size": sum(map(len, files.values())), "member_count": len(files) + 1,
               "internal_manifest_sha256": sha(canonical(manifest)), "inventory_sha256": sha(inventory_bytes),
               "members": inventory["files"], "exclusions": inventory["exclusions"],
               "scan_policy": SCAN_POLICY, "scan_performed": True, "exact_byte_roundtrip_verified": True}
    scan(canonical(receipt), "<receipt>", secrets, json_required=True)
    output = Path(output_directory)
    try:
        output.mkdir(parents=True, exist_ok=False)
    except OSError:
        fail("<output>", "output_exists_or_unwritable")
    owned = []
    try:
        with (output / ARCHIVE).open("xb") as handle:
            owned.append((output / ARCHIVE, os.fstat(handle.fileno()).st_ino))
            handle.write(archive_bytes)
        verify_bytes(bounded_read(output / ARCHIVE, MAX_ARCHIVE_BYTES, "<archive>"), expected_sha256=receipt["archive_sha256"], expected_files=files, secrets=secrets)
        with (output / "receipt.json").open("xb") as handle:
            owned.append((output / "receipt.json", os.fstat(handle.fileno()).st_ino))
            handle.write(canonical(receipt))
    except BaseException as exc:
        # Only remove files created by this invocation; never sweep a directory.
        for path, inode in reversed(owned):
            try:
                current = path.lstat()
                if stat.S_ISREG(current.st_mode) and current.st_ino == inode:
                    path.unlink()
            except OSError:
                pass
        try:
            output.rmdir()
        except OSError:
            pass
        if isinstance(exc, OSError):
            fail("<output>", "output_write_failed")
        raise
    return receipt


def bounded_read(path, limit, label):
    fd = None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            fail(label, "nonregular_or_oversized_input")
        with os.fdopen(fd, "rb") as handle:
            fd = None
            data = handle.read(limit + 1)
        if len(data) > limit or len(data) != info.st_size:
            fail(label, "oversized_or_changed_input")
        return data
    except OSError:
        fail(label, "unreadable_or_symlinked_input")
    finally:
        if fd is not None:
            os.close(fd)


def verify_archive(path, expected_sha256=None, receipt_path=None):
    payload = bounded_read(path, MAX_ARCHIVE_BYTES, "<archive>")
    receipt = parse_metadata(bounded_read(receipt_path, MAX_FILE_BYTES, "<receipt>")) if receipt_path else None
    if receipt_path:
        if (type(receipt) is not dict or receipt.get("format") != FORMAT
                or any(key not in receipt for key in ("archive_sha256", "members", "exclusions", "internal_manifest_sha256", "archive_size"))
                or type(receipt["archive_sha256"]) is not str or not re.fullmatch(r"[0-9a-f]{64}", receipt["archive_sha256"])):
            fail("<receipt>", "invalid_receipt_schema")
        scan(canonical(receipt), "<receipt>", env_secrets(), json_required=True)
        if expected_sha256 is not None and receipt["archive_sha256"] != expected_sha256:
            fail("<receipt>", "expected_hash_mismatch")
        expected_sha256 = receipt["archive_sha256"]
    manifest = verify_bytes(payload, expected_sha256=expected_sha256)
    if receipt is not None and (receipt["members"] != manifest["files"] or receipt["exclusions"] != manifest["exclusions"]
                    or receipt["internal_manifest_sha256"] != sha(canonical(manifest))
                    or receipt["archive_size"] != len(payload)
                    or receipt.get("member_count") != len(manifest["files"]) + 1
                    or receipt.get("raw_size") != sum(entry["size"] for entry in manifest["files"])
                    or receipt.get("inventory_sha256") != manifest.get("inventory_sha256")
                    or receipt.get("scan_policy") != manifest.get("scan_policy")):
        fail("<receipt>", "receipt_manifest_mismatch")
    return {"verified": True, "archive_sha256": sha(payload), "member_count": len(manifest["files"]) + 1,
            "source_files_required": False, "extraction_performed": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    pack = commands.add_parser("pack")
    pack.add_argument("--root", type=Path, required=True)
    pack.add_argument("--inventory", type=Path, required=True)
    pack.add_argument("--output-dir", type=Path, required=True)
    verify = commands.add_parser("verify")
    verify.add_argument("--archive", type=Path, required=True)
    verify.add_argument("--expected-sha256")
    verify.add_argument("--receipt", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "pack":
            result = package(args.root, args.inventory, args.output_dir)
            result = {key: result[key] for key in ("archive_sha256", "archive_size", "raw_size", "member_count")}
        else:
            result = verify_archive(args.archive, args.expected_sha256, args.receipt)
    except PackagingError as exc:
        parser.exit(2, str(exc) + "\n")
    print(json.dumps(result, sort_keys=True))
