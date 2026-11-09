"""Synthetic exact-byte archive/security controls; never use actual credentials."""
from copy import deepcopy
import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tarfile

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("bounded_evidence_package", ROOT / "scripts/reproducibility/package_evidence.py")
m = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(m)


def make_inventory(tmp_path, payload=b'{"normal":true}\n', suffix="json"):
    name = m.PREFIX + "synthetic-study/result." + suffix
    source = tmp_path / "repo" / name
    source.parent.mkdir(parents=True)
    source.write_bytes(payload)
    value = {"schema_version": 1, "files": [{"path": name, "sha256": hashlib.sha256(payload).hexdigest(), "size": len(payload)}],
             "exclusions": ["Unlisted files are intentionally excluded; no discovery walk"]}
    inventory = tmp_path / "inventory.json"
    inventory.write_text(json.dumps(value))
    return source, inventory, value


def test_determinism_exact_byte_roundtrip_and_source_independent_verification(tmp_path):
    payload = b'{\r\n  "normal" : true, "values": [1, 2]\r\n}\r\n'
    source, inventory, _ = make_inventory(tmp_path, payload)
    (source.parent / "unlisted.txt").write_text("not in reviewed inventory")
    first = m.package(tmp_path / "repo", inventory, tmp_path / "one")
    second = m.package(tmp_path / "repo", inventory, tmp_path / "two")
    a, b = (tmp_path / "one" / m.ARCHIVE).read_bytes(), (tmp_path / "two" / m.ARCHIVE).read_bytes()
    assert a == b and first == second
    assert source.read_bytes() == payload
    with tarfile.open(fileobj=io.BytesIO(a), mode="r:gz") as archive:
        assert len(archive.getmembers()) == 2
        member = next(entry for entry in archive if entry.name != m.MANIFEST)
        assert archive.extractfile(member).read() == payload
        assert member.uid == member.gid == member.mtime == 0
        assert member.uname == member.gname == "" and member.mode == 0o644
    source.unlink()  # Verification does not rely on historical absolute paths.
    assert m.verify_archive(tmp_path / "one" / m.ARCHIVE, first["archive_sha256"], tmp_path / "one/receipt.json")["verified"]
    assert "unlisted.txt" not in json.dumps(first)


def test_missing_changed_and_oversized_inputs_fail_without_outputs(tmp_path):
    source, inventory, _ = make_inventory(tmp_path)
    source.write_bytes(b'{"normal":truE}\n')
    with pytest.raises(m.PackagingError, match="size_or_hash_changed"):
        m.package(tmp_path / "repo", inventory, tmp_path / "same-size")
    assert not (tmp_path / "same-size").exists()
    source.write_bytes(b'{"normal":false}\n')
    with pytest.raises(m.PackagingError, match="changed"):
        m.package(tmp_path / "repo", inventory, tmp_path / "bad")
    assert not (tmp_path / "bad").exists()
    source.unlink()
    with pytest.raises(m.PackagingError, match="missing"):
        m.package(tmp_path / "repo", inventory, tmp_path / "missing")
    assert not (tmp_path / "missing").exists()
    with pytest.raises(m.PackagingError, match="file_size_limit"):
        m.package(tmp_path / "repo", inventory, tmp_path / "large", max_file_bytes=1)


@pytest.mark.parametrize("bad", ["/etc/passwd", "../secret", m.PREFIX + "../secret", m.PREFIX + "a/./b", m.PREFIX + "a\\b", m.PREFIX + "a\x00b", "analysis/other/outputs/a"])
def test_traversal_and_scope_rejected_with_generic_path(tmp_path, bad):
    _, inventory, value = make_inventory(tmp_path)
    value["files"][0]["path"] = bad
    inventory.write_text(json.dumps(value))
    with pytest.raises(m.PackagingError) as exc:
        m.package(tmp_path / "repo", inventory, tmp_path / "out")
    assert not (tmp_path / "out").exists()
    assert bad not in str(exc.value)


def test_duplicate_inventory_and_symlink_file_or_parent_rejected(tmp_path):
    source, inventory, value = make_inventory(tmp_path)
    value["files"].append(deepcopy(value["files"][0]))
    inventory.write_text(json.dumps(value))
    with pytest.raises(m.PackagingError, match="duplicate_path"):
        m.package(tmp_path / "repo", inventory, tmp_path / "duplicate")
    value["files"].pop()
    inventory.write_text(json.dumps(value))
    original = source.with_name("original.json")
    source.rename(original)
    source.symlink_to(original)
    with pytest.raises(m.PackagingError, match="symlink"):
        m.package(tmp_path / "repo", inventory, tmp_path / "link")
    source.unlink()
    original.rename(source)
    parent = source.parent
    moved = parent.with_name("real-study")
    parent.rename(moved)
    parent.symlink_to(moved, target_is_directory=True)
    with pytest.raises(m.PackagingError, match="symlink"):
        m.package(tmp_path / "repo", inventory, tmp_path / "parent-link")


@pytest.mark.parametrize("secret", [
    "sk-" + "A" * 30, "sk-ant-" + "a" * 24, "github_pat_" + "X" * 30, "hf_" + "A" * 30,
    "AKIA" + "X" * 16, "-----BEGIN ENCRYPTED PRIVATE KEY-----", "-----BEGIN DSA PRIVATE KEY-----",
    "Bearer " + "A" * 30, "Basic " + "A" * 16, "https://user:synthetic-password@example.invalid",
    "OPENAI_API_KEY=short-value",
    "AIza" + "A" * 32, "glpat-" + "A" * 30, "xoxb-" + "A" * 30,
])
def test_common_secret_rules_fail_before_output_and_do_not_echo_match(tmp_path, secret):
    _, inventory, _ = make_inventory(tmp_path, secret.encode(), "txt")
    with pytest.raises(m.PackagingError) as exc:
        m.package(tmp_path / "repo", inventory, tmp_path / "out")
    assert secret not in str(exc.value)
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("payload", [
    b'{"password":"x"}', b'{"ACCESS_TOKEN":"s"}',
    b'{"password":"x","password":""}',
    b'{"api\\u005fkey":"short"}',
    b'{"x-api-key":"abc"}', b'{"vendor_api_key":"abc"}',
    json.dumps({"nested": json.dumps({"client_secret": "tiny"})}).encode(),
    b'{"text":"\\u0073\\u006b-' + b'A' * 30 + b'"}',
])
def test_json_short_duplicate_unicode_and_nested_credentials_are_scanned(tmp_path, payload):
    _, inventory, _ = make_inventory(tmp_path, payload)
    with pytest.raises(m.PackagingError):
        m.package(tmp_path / "repo", inventory, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_documented_status_placeholders_pass_but_direct_present_password_does_not(tmp_path):
    payload = json.dumps({"credential_status": {"ANTHROPIC_API_KEY": "present"}, "api_key": None, "password": "<redacted>"}).encode()
    _, inventory, _ = make_inventory(tmp_path, payload)
    assert m.package(tmp_path / "repo", inventory, tmp_path / "safe")["scan_performed"]
    with pytest.raises(m.PackagingError, match="json_credential_field"):
        m.scan(b'{"password":"present"}', "synthetic.json", (), json_required=True)


def test_python_annotations_and_environment_reads_do_not_exempt_literal_secrets(tmp_path):
    source = b'''import os
API_KEY = None
api_key: str
api_key = os.getenv("ANTHROPIC_API_KEY")
api_key = os.environ.get("OPENAI_API_KEY", None)
def example(api_key: str | None = None):
    return api_key
'''
    _, inventory, _ = make_inventory(tmp_path, source, "py")
    assert m.package(tmp_path / "repo", inventory, tmp_path / "out")["scan_performed"]
    for text in ('API_KEY = "short"', 'def example(api_key: str = "short"): pass',
                 'credentials = {"x-api-key": "short"}', 'api_key = os.getenv("OPENAI_API_KEY", "short")'):
        with pytest.raises(m.PackagingError):
            m.scan(text.encode(), "synthetic.py", ())


@pytest.mark.parametrize("text", ['"password": "abc"', "'api_key': abc", '"vendor_api_key": x', 'password: "present"'])
def test_yaml_quoted_credential_keys_block_short_literals(text):
    with pytest.raises(m.PackagingError, match="yaml_credential_field"):
        m.scan(text.encode(), "synthetic.yaml", ())


def test_yaml_explicit_empty_and_scoped_status_values_remain_narrow():
    m.scan(b'''credential_status:
  "ANTHROPIC_API_KEY": present
password: null
api_key: ""
private_key: '<redacted>'
''', "synthetic.yaml", ())
    with pytest.raises(m.PackagingError, match="yaml_credential_field"):
        m.scan(b'credential_status:\n  api_key: arbitrary_nonempty_value\n', "synthetic.yaml", ())


def test_current_environment_value_scanned_without_metadata_or_error_leak(tmp_path, monkeypatch):
    secret = "synthetic-current-environment-value-763"
    monkeypatch.setenv("TEST_PACKAGING_ACCESS_TOKEN", secret)
    _, inventory, _ = make_inventory(tmp_path, json.dumps({"ordinary": secret}).encode())
    with pytest.raises(m.PackagingError) as exc:
        m.package(tmp_path / "repo", inventory, tmp_path / "out")
    assert str(exc.value).endswith(": current_environment_secret")
    assert secret not in str(exc.value) and "TEST_PACKAGING_ACCESS_TOKEN" not in str(exc.value)


def test_environment_control_flags_are_not_treated_as_secret_values(tmp_path, monkeypatch):
    monkeypatch.setenv("TOKENIZERS_PARALLELISM", "false")
    monkeypatch.setenv("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")
    monkeypatch.setenv("MAX_TOKEN_COUNT", "true")
    _, inventory, _ = make_inventory(tmp_path, b'{"normal":true,"flag":false,"count":1}\n')
    assert m.package(tmp_path / "repo", inventory, tmp_path / "out")["scan_performed"]


def test_member_name_and_exclusion_metadata_are_scanned_before_any_output(tmp_path):
    _, inventory, value = make_inventory(tmp_path)
    secret = "sk-" + "Z" * 30
    value["exclusions"] = [secret]
    inventory.write_text(json.dumps(value))
    with pytest.raises(m.PackagingError) as exc:
        m.package(tmp_path / "repo", inventory, tmp_path / "out")
    assert secret not in str(exc.value) and not (tmp_path / "out").exists()
    value["exclusions"] = []
    value["files"][0]["path"] = m.PREFIX + secret + ".txt"
    inventory.write_text(json.dumps(value))
    with pytest.raises(m.PackagingError) as exc:
        m.package(tmp_path / "repo", inventory, tmp_path / "out")
    assert secret not in str(exc.value)


def test_non_utf8_input_and_existing_output_fail_safely(tmp_path):
    _, inventory, _ = make_inventory(tmp_path, b'\xff', "txt")
    with pytest.raises(m.PackagingError, match="non_utf8"):
        m.package(tmp_path / "repo", inventory, tmp_path / "invalid")
    assert not (tmp_path / "invalid").exists()


def test_exclusive_output_and_cleanup_after_owned_archive_verification_failure(tmp_path, monkeypatch):
    _, inventory, _ = make_inventory(tmp_path)
    destination = tmp_path / "existing"
    destination.mkdir()
    (destination / "keep.txt").write_text("existing data")
    with pytest.raises(m.PackagingError, match="output_exists"):
        m.package(tmp_path / "repo", inventory, destination)
    assert (destination / "keep.txt").read_text() == "existing data"
    original = m.verify_bytes
    calls = []
    def failing_second_verify(*args, **kwargs):
        calls.append(1)
        if len(calls) == 2:
            raise m.PackagingError("<archive>: synthetic_post_write_failure")
        return original(*args, **kwargs)
    monkeypatch.setattr(m, "verify_bytes", failing_second_verify)
    with pytest.raises(m.PackagingError, match="synthetic_post_write_failure"):
        m.package(tmp_path / "repo", inventory, tmp_path / "new")
    assert not (tmp_path / "new").exists()


def test_verify_rejects_oversized_archive_before_reading_payload(tmp_path, monkeypatch):
    archive = tmp_path / "large.gz"
    with archive.open("wb") as handle:
        handle.truncate(m.MAX_ARCHIVE_BYTES + 1)
    with pytest.raises(m.PackagingError, match="oversized"):
        m.verify_archive(archive)


def test_archive_tamper_extra_member_and_symlink_rejected(tmp_path):
    _, inventory, _ = make_inventory(tmp_path)
    receipt = m.package(tmp_path / "repo", inventory, tmp_path / "out")
    data = (tmp_path / "out" / m.ARCHIVE).read_bytes()
    with pytest.raises(m.PackagingError, match="compressed_hash_mismatch"):
        m.verify_bytes(data + b"extra", expected_sha256=receipt["archive_sha256"], secrets=())
    with pytest.raises(m.PackagingError, match="extra_data"):
        m.verify_bytes(data + b"\x00", secrets=())
    raw = io.BytesIO()
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as original, tarfile.open(fileobj=raw, mode="w", format=tarfile.USTAR_FORMAT) as changed:
        for member in original:
            changed.addfile(member, original.extractfile(member))
        link = tarfile.TarInfo(m.PREFIX + "zzzz-link")
        link.type, link.linkname = tarfile.SYMTYPE, "/etc/passwd"
        link.mode, link.mtime = 0o644, 0
        changed.addfile(link)
    compressed = io.BytesIO()
    with gzip.GzipFile(fileobj=compressed, mode="wb", filename="", mtime=0) as stream:
        stream.write(raw.getvalue())
    with pytest.raises(m.PackagingError, match="unsafe_member"):
        m.verify_bytes(compressed.getvalue(), secrets=())


def test_malformed_manifest_and_receipt_errors_are_sanitized(tmp_path):
    _, inventory, _ = make_inventory(tmp_path)
    m.package(tmp_path / "repo", inventory, tmp_path / "out")
    receipt = tmp_path / "bad-receipt.json"
    receipt.write_text("[]")
    with pytest.raises(m.PackagingError, match="invalid_receipt_schema"):
        m.verify_archive(tmp_path / "out" / m.ARCHIVE, receipt_path=receipt)
    archive = m.build_archive({}, [])
    with pytest.raises(m.PackagingError, match="unknown_archive_format"):
        m.verify_bytes(archive, secrets=())
    receipt.write_text((tmp_path / "out/receipt.json").read_text())
    changed = json.loads(receipt.read_text())
    changed["member_count"] += 1
    receipt.write_text(json.dumps(changed))
    with pytest.raises(m.PackagingError, match="receipt_manifest_mismatch"):
        m.verify_archive(tmp_path / "out" / m.ARCHIVE, receipt_path=receipt)
