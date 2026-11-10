"""Launch one explicitly enabled replay attempt under a pinned study reservation.

There is deliberately no batch loop. Every attempt consumes its full reservation,
including interrupted attempts; settling actual cost never refunds capacity or
permits an implicit retry. The manifest pins runtime/config/fixture/task bytes.
Only the selected task prompt is passed to the model runtime. References and
grading results are never loaded here. This client ledger is not a provider-side
spending limit or a guarantee about charges after network failure.
"""

from __future__ import annotations

import argparse
from decimal import Decimal
import fcntl
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import tempfile


class LaunchError(ValueError):
    """A launch lacks a valid frozen contract or available reservation."""


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise LaunchError("duplicate JSON key")
        result[key] = value
    return result


def _parse(data):
    def reject(value):
        raise LaunchError("nonfinite JSON constant")
    value = json.loads(data, object_pairs_hook=_pairs,
                       parse_constant=reject)
    json.dumps(value, allow_nan=False)
    return value


def _load(path):
    return _parse(Path(path).read_bytes())


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _money(value):
    if type(value) not in (int, float, str):
        raise LaunchError("invalid cost")
    try:
        number = Decimal(str(value))
    except Exception as exc:
        raise LaunchError("invalid cost") from exc
    if not number.is_finite() or number <= 0:
        raise LaunchError("cost must be finite and positive")
    return number


def _validated_snapshot(path, expected_sha256):
    path = Path(path).resolve()
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise LaunchError("launch manifest digest mismatch")
    manifest = _parse(raw)
    if type(manifest.get("schema_version")) is not int or manifest["schema_version"] != 1:
        raise LaunchError("unknown launch manifest version")
    if manifest.get("offline_integration_passed") is not True:
        raise LaunchError("offline integration has not passed")
    if manifest.get("mode") != "bounded_frozen_observations":
        raise LaunchError("unsupported execution mode")
    artifacts = manifest.get("artifacts", {})
    required = {"launcher", "runtime", "replay", "runtime_config", "fixture_package", "tasks", "integration_evidence"}
    if not required <= artifacts.keys():
        raise LaunchError("missing frozen artifact")
    captured = {}
    for name, item in artifacts.items():
        source = Path(item["path"])
        if not source.is_absolute() or not source.is_file():
            raise LaunchError("frozen artifact missing or changed")
        data = source.read_bytes()
        if hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise LaunchError("frozen artifact missing or changed")
        captured[name] = data
    local = Path(__file__).resolve().parent
    if (Path(artifacts["launcher"]["path"]).resolve() != Path(__file__).resolve()
            or Path(artifacts["runtime"]["path"]).resolve() != local / "run_replay.py"
            or Path(artifacts["replay"]["path"]).resolve() != local / "replay.py"):
        raise LaunchError("manifest must pin this checkout's runtime and replay")
    config = _parse(captured["runtime_config"])
    package = config.get("fixture_package", {})
    if (package.get("path") != artifacts["fixture_package"]["path"]
            or package.get("sha256") != artifacts["fixture_package"]["sha256"]):
        raise LaunchError("runtime fixture binding mismatch")
    attempts = manifest.get("attempts")
    if type(attempts) is not list or not attempts:
        raise LaunchError("no scheduled attempts")
    ids = []
    total = Decimal(0)
    for attempt in attempts:
        aid = attempt.get("attempt_id")
        if not isinstance(aid, str) or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", aid) is None:
            raise LaunchError("invalid attempt ID")
        ids.append(aid)
        cap = _money(attempt["reserved_cost_usd"])
        if cap < _money(config["budgets"]["max_cost_usd"]):
            raise LaunchError("attempt reservation below runtime cap")
        total += cap
    if len(set(ids)) != len(ids) or total > _money(manifest["max_total_usd"]):
        raise LaunchError("duplicate attempts or scheduled cost exceeds cap")
    enabled = manifest.get("enabled_attempt_ids")
    if type(enabled) is not list or len(set(enabled)) != len(enabled) or not set(enabled) <= set(ids):
        raise LaunchError("invalid enabled attempts")
    for field in ("ledger_directory", "output_root"):
        if not Path(manifest[field]).is_absolute():
            raise LaunchError("controller directories must be absolute")
    return manifest, config, captured


def validate_manifest(path, expected_sha256):
    manifest, config, _ = _validated_snapshot(path, expected_sha256)
    return manifest, config


def _reserve(manifest, manifest_sha256, attempt):
    directory = Path(manifest["ledger_directory"])
    directory.mkdir(parents=True, exist_ok=True)
    # POSIX advisory locking serializes cooperating launchers on this filesystem.
    with (directory / "ledger.lock").open("a+") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        reservations = [_load(p) for p in directory.glob("*.reservation.json")]
        if any(r["manifest_sha256"] != manifest_sha256 for r in reservations):
            raise LaunchError("ledger belongs to another manifest")
        if any(r["attempt_id"] == attempt["attempt_id"] for r in reservations):
            raise LaunchError("attempt already reserved; no implicit retry")
        used = sum((_money(r["reserved_cost_usd"]) for r in reservations), Decimal(0))
        cap = _money(attempt["reserved_cost_usd"])
        if used + cap > _money(manifest["max_total_usd"]):
            raise LaunchError("study reservation cap exhausted")
        receipt = {"schema_version": 1, "manifest_sha256": manifest_sha256,
                   **attempt, "reservation_status": "consumed_before_execution"}
        target = directory / (attempt["attempt_id"] + ".reservation.json")
        with target.open("x") as handle:
            json.dump(receipt, handle, indent=2, allow_nan=False)
            handle.write("\n")
        return receipt


def launch_one(manifest_path, expected_sha256, attempt_id, *, live=False, transport=None):
    manifest, config, captured = _validated_snapshot(manifest_path, expected_sha256)
    if attempt_id not in manifest["enabled_attempt_ids"]:
        raise LaunchError("attempt is not enabled for launch")
    if transport is None and not live:
        raise LaunchError("live provider access requires an explicit live invocation")
    if transport is not None and live:
        raise LaunchError("cannot mix live and injected transports")
    attempt = next(a for a in manifest["attempts"] if a["attempt_id"] == attempt_id)
    tasks = _parse(captured["tasks"])
    matches = [t for t in tasks if t["id"] == attempt["task_id"]]
    if len(matches) != 1 or not isinstance(matches[0].get("prompt"), str):
        raise LaunchError("task prompt is missing or ambiguous")
    # Execute only the captured, verified source bytes in a private snapshot.
    # Concurrent edits to the development checkout cannot change this attempt.
    with tempfile.TemporaryDirectory(prefix="frozen-replay-runtime-") as directory:
        snapshot = Path(directory)
        for role, name in (("runtime", "run_replay.py"), ("replay", "replay.py")):
            source = snapshot / name
            source.write_bytes(captured[role])
            source.chmod(0o444)
        spec = importlib.util.spec_from_file_location("_one_attempt_runtime", snapshot / "run_replay.py")
        runtime = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(runtime)
        runtime.validate_config(config)
        _reserve(manifest, expected_sha256, attempt)
        return runtime.run_attempt(config, matches[0]["prompt"], manifest["output_root"],
                                   attempt["task_id"], attempt["replicate_id"], attempt_id,
                                   transport=transport, live=live)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--attempt", required=True)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = launch_one(args.manifest, args.expected_sha256, args.attempt, live=args.live)
        print(json.dumps({k: result.get(k) for k in ("attempt_id", "terminal_status", "stop_reason", "known_cost_usd")}, indent=2))
    except (LaunchError, ValueError, OSError, KeyError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
