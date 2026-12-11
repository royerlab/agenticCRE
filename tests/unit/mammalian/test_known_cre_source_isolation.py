"""Regression tests for known-CRE lookup fault isolation.

In an earlier benchmark the ENCODE SCREEN primary endpoint refused every
connection and the fallback answered POST with HTTP 405. Three of the four
mammalian runs lost the endogenous-CRE warm-start arm outright. The fourth lost
it at first, guessed ``sources=["refseq"]`` and was rejected, then recovered
elements by passing ``sources=["ncbi_rfe"]`` by hand -- which is also the proof
that RefSeq was up the whole time. Four faults produced that:

* ``fetch_known_cres`` had no per-source ``try``/``except``, so the ENCODE
  ``RuntimeError`` aborted the call before ``fetch_ncbi_rfe_cres`` ran --
  one run then reported RefSeq Functional Elements as unreachable with no
  request sent;
* the error text merged one outage and one method rejection into a single
  "failed for all endpoints" blob carrying the raw urllib3 object repr;
* the endpoint list was hardcoded, so recovery needed a code change; and
* ``entrez_request`` bounded nothing, so the last call of one run died on the
  1800 s MCP idle limit instead of on a network error.

Three mechanisms from the first submitted fix are tested against here, not for:

* a partial failure must NOT reach the agent as an empty record set with the
  reason hidden in a per-row column that a 0-row frame cannot carry. The reason
  is a TOP-LEVEL key on the tool payload;
* an endpoint that failed once must be dialled again for the next gene. A
  process-lifetime dead-endpoint memo turned one blip into an ENCODE outage for
  the life of a long-lived MCP process;
* the Entrez bound belongs to the socket the call owns.
  ``socket.setdefaulttimeout`` is process-global, and all five MCP servers here
  are ``create_sdk_mcp_server``, so they share the agent's process with 54
  ``asyncio.to_thread`` sites under ``src/agenticcre/mcp/``.
"""

from __future__ import annotations

import contextlib
import json
import socket
import threading
import time
import urllib.request
from typing import Any

import pandas as pd
import pytest

pytest.importorskip("requests")


# --------------------------------------------------------------------------- #
# fixtures / doubles
# --------------------------------------------------------------------------- #
def _window():
    from agenticcre.annotations.gene_coords import GeneWindow

    return GeneWindow(
        gene_symbol="TNNT2",
        species="human",
        gene_id="7139",
        chrom="chr1",
        tss=201359014,
        start=201259014,
        end=201459014,
        strand="-",
        accession="NC_000001.11",
        assembly="GRCh38",
    )


def _empty_ncbi_frame() -> pd.DataFrame:
    """What ncbi_rfe.py:92 returns for a window with no ``regulatory`` features."""
    from agenticcre.annotations import KNOWN_CRE_COLUMNS

    return pd.DataFrame(columns=KNOWN_CRE_COLUMNS)


def _one_row_ncbi_frame() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "source": "ncbi_rfe",
                "cre_id": "RFE1",
                "chrom": "chr1",
                "start": 201300000,
                "end": 201300400,
                "biotype": "enhancer",
                "evidence": "RefSeq",
            }
        ]
    )


def _refused() -> Exception:
    """The primary-endpoint failure of the earlier benchmark, verbatim in shape."""
    import requests

    return requests.exceptions.ConnectionError(
        "HTTPSConnectionPool(host='screen-v13.api.wenglab.org', port=443): Max "
        "retries exceeded with url: /dataws/cre_table (Caused by "
        "NewConnectionError('<urllib3.connection.HTTPSConnection object at "
        "0x14bdb6490280>: Failed to establish a new connection: [Errno 111] "
        "Connection refused'))"
    )


def _http_405() -> Exception:
    """The fallback-endpoint failure of the earlier benchmark: the URL does not accept POST."""
    import requests

    class _Resp:
        status_code = 405

    exc = requests.exceptions.HTTPError(
        "405 Client Error: Method Not Allowed for url: "
        "https://screen.encodeproject.org/api/dataws/cre_table"
    )
    exc.response = _Resp()  # type: ignore[assignment]
    return exc


class _JsonResponse:
    def __init__(self, payload: Any) -> None:
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> Any:
        return self._payload


def _screen_payload() -> dict[str, Any]:
    return {
        "rows": [
            {
                "accession": "EH38E1234567",
                "chrom": "chr1",
                "start": 201310000,
                "end": 201310350,
                "ccre_group": "pELS",
                "h3k27ac": "strong",
            }
        ]
    }


def _run3_encode_failure(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    """Make the ENCODE arm fail exactly as it did in the earlier benchmark, cache-free."""
    import requests

    from agenticcre.annotations import encode_screen

    failures = [_refused(), _http_405()]

    def fake_post(url: str, json: Any = None, timeout: Any = None):  # noqa: A002
        raise failures.pop(0)

    monkeypatch.setattr(requests, "post", fake_post)
    monkeypatch.setattr(encode_screen, "_cache_dir", lambda: tmp_path / "screen_cache")
    monkeypatch.setattr(encode_screen, "resolve_gene_window", lambda *a, **k: _window())


def _payload_without_columns(payload: dict[str, Any]) -> str:
    """Serialise the tool payload with ``columns`` removed.

    The first submitted fix left the reason only in a per-row ``source_errors``
    column, so on a 0-row frame the bare column NAME in ``columns`` was the sole
    residue and no reason text reached the agent. Dropping ``columns`` here means
    a column name alone cannot satisfy the assertion.
    """
    stripped = {k: v for k, v in payload.items() if k != "columns"}
    return json.dumps(stripped)


# --------------------------------------------------------------------------- #
# A. the silent zero -- a partial failure must not read as "no known CREs"
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "ncbi_frame_factory, expected_count",
    [(_empty_ncbi_frame, 0), (_one_row_ncbi_frame, 1)],
    ids=["ncbi_rfe_returns_zero_rows", "ncbi_rfe_returns_one_row"],
)
def test_partial_failure_reason_is_a_top_level_key(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
    ncbi_frame_factory,
    expected_count: int,
) -> None:
    """An infrastructure failure may never arrive as a scientific claim.

    ncbi_rfe.py:92 returns an empty frame for any window with no ``regulatory``
    features, so the zero-row branch is reached by a SUCCESSFUL ncbi_rfe call,
    not by a failing one. With both ENCODE endpoints dead every known-CRE call
    rests on RefSeq alone, and an empty result with the reason dropped tells the
    agent there are no known CREs near this gene.
    """
    from agenticcre.annotations import gene_coords, ncbi_rfe
    from agenticcre.sdk.tools.mammalian_tools import mammalian_known_cres

    _run3_encode_failure(monkeypatch, tmp_path)
    monkeypatch.setattr(ncbi_rfe, "fetch_ncbi_rfe_cres", lambda **k: ncbi_frame_factory())
    monkeypatch.setattr(gene_coords, "resolve_gene_window", lambda *a, **k: _window())

    payload = mammalian_known_cres("TNNT2", "human")

    assert payload["count"] == expected_count
    text = _payload_without_columns(payload)
    assert "encode_screen" in text, (
        "the failed source is not named anywhere in the payload; the caller "
        "cannot tell partial coverage from a genuinely empty region"
    )
    assert ("unreachable" in text) or ("HTTP 405" in text), (
        "no reason reached the agent: an infrastructure failure was converted "
        "into the claim 'no known CREs near this gene'"
    )


def test_partial_failure_note_is_absent_when_every_source_succeeds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The note must mean something. It appears only when a source failed."""
    from agenticcre.annotations import encode_screen, gene_coords, ncbi_rfe
    from agenticcre.sdk.tools.mammalian_tools import mammalian_known_cres

    monkeypatch.setattr(
        encode_screen, "fetch_encode_screen_cres", lambda **k: _one_row_ncbi_frame()
    )
    monkeypatch.setattr(ncbi_rfe, "fetch_ncbi_rfe_cres", lambda **k: _one_row_ncbi_frame())
    monkeypatch.setattr(gene_coords, "resolve_gene_window", lambda *a, **k: _window())

    payload = mammalian_known_cres("TNNT2", "human")

    text = _payload_without_columns(payload)
    assert "unreachable" not in text
    assert "PARTIAL COVERAGE" not in text


def test_encode_outage_does_not_suppress_ncbi_rfe(monkeypatch: pytest.MonkeyPatch) -> None:
    """One run reported RefSeq unreachable without a request being sent."""
    from agenticcre import annotations
    from agenticcre.annotations import encode_screen, gene_coords, ncbi_rfe

    ncbi_calls: list[dict] = []

    def boom(**kwargs):
        raise RuntimeError("ENCODE SCREEN cCRE lookup unavailable, 2 endpoints tried: ...")

    def ok(**kwargs):
        ncbi_calls.append(kwargs)
        return _one_row_ncbi_frame()

    monkeypatch.setattr(encode_screen, "fetch_encode_screen_cres", boom)
    monkeypatch.setattr(ncbi_rfe, "fetch_ncbi_rfe_cres", ok)
    monkeypatch.setattr(gene_coords, "resolve_gene_window", lambda *a, **k: _window())

    df = annotations.fetch_known_cres("TNNT2", "human")

    assert ncbi_calls, "ncbi_rfe was never called: one source's outage killed the other"
    assert list(df["source"]) == ["ncbi_rfe"]
    assert "encode_screen" in str(df.attrs.get("source_errors"))


def test_total_failure_names_every_requested_source(monkeypatch: pytest.MonkeyPatch) -> None:
    """A total outage stays loud, and may not blame a source it never contacted."""
    from agenticcre import annotations
    from agenticcre.annotations import encode_screen, ncbi_rfe

    monkeypatch.setattr(
        encode_screen,
        "fetch_encode_screen_cres",
        lambda **k: (_ for _ in ()).throw(RuntimeError("screen down")),
    )
    monkeypatch.setattr(
        ncbi_rfe,
        "fetch_ncbi_rfe_cres",
        lambda **k: (_ for _ in ()).throw(RuntimeError("entrez down")),
    )

    with pytest.raises(RuntimeError) as excinfo:
        annotations.fetch_known_cres("TNNT2", "human")

    message = str(excinfo.value)
    assert "encode_screen" in message
    assert "ncbi_rfe" in message
    assert "screen down" in message
    assert "entrez down" in message


def test_unknown_source_still_raises_before_any_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A typo is a caller error, not a source outage. It must not be swallowed."""
    from agenticcre import annotations
    from agenticcre.annotations import encode_screen

    monkeypatch.setattr(
        encode_screen,
        "fetch_encode_screen_cres",
        lambda **k: pytest.fail("a request was sent for an unsupported source"),
    )

    with pytest.raises(ValueError, match="Unsupported known-CRE source"):
        annotations.fetch_known_cres("TNNT2", "human", sources=["refseq"])


# --------------------------------------------------------------------------- #
# B. availability -- a failed endpoint is retried for the next gene
# --------------------------------------------------------------------------- #
def test_failed_endpoint_is_retried_for_the_next_gene(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    """One blip must not disable ENCODE for the life of the MCP process.

    Every MCP server here is ``create_sdk_mcp_server``, so the process outlives
    the whole design session. A dead-endpoint memo keyed on
    ``requests.exceptions.ConnectionError`` -- whose own reason string reads
    "connection refused, or DNS failure" -- turns one refused connect into an
    ENCODE outage for every later gene, and the measured saving is under half a
    second per run.
    """
    import requests

    from agenticcre.annotations import encode_screen

    attempts: list[str] = []
    healthy_from_attempt = 3

    def fake_post(url: str, json: Any = None, timeout: Any = None):  # noqa: A002
        attempts.append(url)
        if len(attempts) < healthy_from_attempt:
            raise _refused()
        return _JsonResponse(_screen_payload())

    monkeypatch.setattr(requests, "post", fake_post)
    monkeypatch.setattr(encode_screen, "_cache_dir", lambda: tmp_path / "screen_cache")
    monkeypatch.setattr(encode_screen, "resolve_gene_window", lambda *a, **k: _window())

    with pytest.raises(RuntimeError):
        encode_screen.fetch_encode_screen_cres("TNNT2", "human", use_cache=False)

    before = len(attempts)
    df = encode_screen.fetch_encode_screen_cres("MYH6", "human", use_cache=False)

    assert len(attempts) > before, (
        "gene 2 issued no POST at all: an endpoint that failed once was struck "
        "off for the rest of the process"
    )
    assert len(df) == 1, "gene 2 got no rows from a healthy service"


def test_error_text_separates_unreachable_from_method_rejected(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    """One outage and one method rejection are two faults, reported as two."""
    from agenticcre.annotations import encode_screen

    _run3_encode_failure(monkeypatch, tmp_path)

    with pytest.raises(RuntimeError) as excinfo:
        encode_screen.fetch_encode_screen_cres("TNNT2", "human", use_cache=False)

    message = str(excinfo.value)
    assert "unreachable" in message
    assert "HTTP 405" in message
    # The urllib3 object repr is what made five identical failures read as a
    # broken pipeline in a reviewer's trace.
    assert "urllib3" not in message
    assert "Max retries exceeded" not in message
    # And the source that still works has to be named, not rediscovered by hand
    # the way an earlier run rediscovered it.
    assert 'sources=["ncbi_rfe"]' in message


def test_identical_failures_collapse_into_one_clause(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    """Both endpoints refused for the same reason: say the reason once."""
    import requests

    from agenticcre.annotations import encode_screen

    monkeypatch.setattr(
        requests, "post", lambda *a, **k: (_ for _ in ()).throw(_refused())
    )
    monkeypatch.setattr(encode_screen, "_cache_dir", lambda: tmp_path / "screen_cache")
    monkeypatch.setattr(encode_screen, "resolve_gene_window", lambda *a, **k: _window())

    with pytest.raises(RuntimeError) as excinfo:
        encode_screen.fetch_encode_screen_cres("TNNT2", "human", use_cache=False)

    message = str(excinfo.value)
    assert message.count("unreachable") == 1
    assert encode_screen.SCREEN_PRIMARY_URL in message
    assert encode_screen.SCREEN_FALLBACK_URL in message


def test_endpoint_list_is_overridable(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    """Both shipped endpoints are dead; recovery must not need a code change."""
    import requests

    from agenticcre.annotations import encode_screen

    attempts: list[str] = []

    def fake_post(url: str, json: Any = None, timeout: Any = None):  # noqa: A002
        attempts.append(url)
        raise _refused()

    monkeypatch.setattr(requests, "post", fake_post)
    monkeypatch.setattr(encode_screen, "_cache_dir", lambda: tmp_path / "screen_cache")
    monkeypatch.setattr(encode_screen, "resolve_gene_window", lambda *a, **k: _window())
    monkeypatch.setenv("AGENTICCRE_SCREEN_URLS", "https://screen.example.org/cre_table")

    with pytest.raises(RuntimeError):
        encode_screen.fetch_encode_screen_cres("TNNT2", "human", use_cache=False)

    assert attempts == ["https://screen.example.org/cre_table"]


# --------------------------------------------------------------------------- #
# C. the Entrez bound belongs to the call, not to the process
# --------------------------------------------------------------------------- #
def test_entrez_request_bounds_the_socket_the_call_owns(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``Bio.Entrez._open`` calls ``urlopen(request)`` with no timeout argument.

    The bound has to reach THAT call, not ``socket.setdefaulttimeout``.
    """
    pytest.importorskip("Bio")
    from Bio import Entrez

    from agenticcre.annotations import gene_coords

    seen: dict[str, Any] = {}

    def fake_urlopen(request, *args, **kwargs):
        seen["timeout"] = kwargs.get("timeout")
        return "handle"

    monkeypatch.setattr(gene_coords, "configure_entrez", lambda: Entrez)
    monkeypatch.setattr(gene_coords, "throttle_entrez", lambda *a, **k: None)
    monkeypatch.setattr(Entrez, "urlopen", fake_urlopen, raising=False)

    assert gene_coords.entrez_request(lambda **k: Entrez.urlopen("req")) == "handle"
    assert seen["timeout"] == gene_coords.ENTREZ_TIMEOUT_SECONDS


def test_entrez_timeout_is_configurable(monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("Bio")
    from Bio import Entrez

    from agenticcre.annotations import gene_coords

    seen: dict[str, Any] = {}

    def fake_urlopen(request, *args, **kwargs):
        seen["timeout"] = kwargs.get("timeout")
        return "handle"

    monkeypatch.setattr(gene_coords, "configure_entrez", lambda: Entrez)
    monkeypatch.setattr(gene_coords, "throttle_entrez", lambda *a, **k: None)
    monkeypatch.setattr(Entrez, "urlopen", fake_urlopen, raising=False)
    monkeypatch.setenv("AGENTICCRE_ENTREZ_TIMEOUT", "7")

    gene_coords.entrez_request(lambda **k: Entrez.urlopen("req"))
    assert seen["timeout"] == 7.0


def test_entrez_bound_does_not_leak_to_the_process_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Two overlapping calls, the second outliving the first.

    ``socket.setdefaulttimeout`` with save/restore leaks here: the inner call
    saves the outer call's 30.0 and restores it after the outer call has already
    restored ``None``, leaving the process default at 30.0 for good.
    """
    pytest.importorskip("Bio")
    from agenticcre.annotations import gene_coords

    monkeypatch.setattr(gene_coords, "configure_entrez", lambda: None)
    monkeypatch.setattr(gene_coords, "throttle_entrez", lambda *a, **k: None)

    second_started = threading.Event()
    first_done = threading.Event()
    observed: dict[str, Any] = {}
    before = socket.getdefaulttimeout()

    def first_body(**kwargs):
        second_started.wait(5)
        return "one"

    def second_body(**kwargs):
        second_started.set()
        first_done.wait(5)
        observed["inside_second"] = socket.getdefaulttimeout()
        return "two"

    def run_second():
        gene_coords.entrez_request(second_body)

    thread = threading.Thread(target=run_second, daemon=True)
    thread.start()
    gene_coords.entrez_request(first_body)
    first_done.set()
    thread.join(timeout=10)

    assert observed["inside_second"] == before
    assert socket.getdefaulttimeout() == before, (
        "the process socket default leaked; every later socket in this process, "
        "including cellxgene_census over S3/TileDB, inherits the Entrez bound"
    )


def test_unrelated_socket_does_not_inherit_the_entrez_bound(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A co-resident tool's socket, created while an Entrez call is in flight."""
    pytest.importorskip("Bio")
    from agenticcre.annotations import gene_coords

    monkeypatch.setattr(gene_coords, "configure_entrez", lambda: None)
    monkeypatch.setattr(gene_coords, "throttle_entrez", lambda *a, **k: None)

    in_flight = threading.Event()
    observed = threading.Event()
    result: dict[str, Any] = {}
    before = socket.getdefaulttimeout()

    def other_tool() -> None:
        in_flight.wait(5)
        sock = socket.socket()
        try:
            result["timeout"] = sock.gettimeout()
        finally:
            sock.close()
        observed.set()

    def entrez_body(**kwargs):
        in_flight.set()
        observed.wait(5)
        return "handle"

    thread = threading.Thread(target=other_tool, daemon=True)
    thread.start()
    gene_coords.entrez_request(entrez_body)
    thread.join(timeout=10)

    assert result["timeout"] == before, (
        "an unrelated socket inherited the Entrez bound; "
        "mammalian_list_celltypes over S3/TileDB can legitimately exceed it"
    )


# --------------------------------------------------------------------------- #
# D. the bound still bites, on both phases
# --------------------------------------------------------------------------- #
@contextlib.contextmanager
def _stalled_server(headers: bytes | None = None):
    """Accept the connection, optionally answer headers, then answer nothing."""
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", 0))
    listener.listen(8)
    listener.settimeout(0.25)
    port = listener.getsockname()[1]
    held: list[socket.socket] = []
    stop = threading.Event()

    def serve() -> None:
        while not stop.is_set():
            try:
                conn, _ = listener.accept()
            except OSError:
                continue
            held.append(conn)
            if headers is not None:
                with contextlib.suppress(OSError):
                    conn.recv(65536)
                    conn.sendall(headers)

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    try:
        yield port
    finally:
        stop.set()
        thread.join(timeout=3)
        for conn in held:
            conn.close()
        listener.close()


def _entrez_get(port: int, path: str = "/entrez/eutils/efetch.fcgi?db=nuccore"):
    """The same shape ``Entrez._build_request`` produces for an efetch GET."""
    return urllib.request.Request(f"http://127.0.0.1:{port}{path}", method="GET")


def _within(limit: float, call):
    """Run ``call`` and fail if it outruns ``limit`` seconds.

    An unbounded request against a server that never answers hangs forever --
    which killed an earlier run on the 1800 s MCP idle limit. Running it on a
    side thread turns that hang into a fast, readable failure instead of a
    stalled test session.
    """
    outcome: dict[str, Any] = {}

    def run() -> None:
        try:
            outcome["value"] = call()
        except BaseException as exc:  # noqa: BLE001 - re-raised on the main thread
            outcome["error"] = exc

    thread = threading.Thread(target=run, daemon=True)
    started = time.monotonic()
    thread.start()
    thread.join(limit)
    if thread.is_alive():
        pytest.fail(f"the request did not return within {limit}s; nothing bounds it")
    if "error" in outcome:
        raise outcome["error"]
    return outcome["value"], time.monotonic() - started


def _count_urlopen_attempts(monkeypatch: pytest.MonkeyPatch, entrez) -> dict[str, int]:
    """Count how many times ``Bio.Entrez`` actually dials out."""
    tally = {"count": 0}
    real = entrez.urlopen

    def counting(request, *args, **kwargs):
        tally["count"] += 1
        return real(request, *args, **kwargs)

    monkeypatch.setattr(entrez, "urlopen", counting, raising=False)
    return tally


def test_bound_bites_on_the_header_phase(monkeypatch: pytest.MonkeyPatch) -> None:
    """The server accepts and never answers. The call must not hang.

    Also pins the retry count. ``h.getresponse()`` sits outside urllib's
    OSError -> URLError wrapper (request.py:1346-1352), so the timeout arrives
    as a bare ``TimeoutError``. ``Bio.Entrez._open`` catches ``HTTPError`` and
    ``URLError`` only, so it never sees this one and never retries: the header
    phase costs one bound, not ``max_tries`` bounds plus the sleeps.
    """
    pytest.importorskip("Bio")
    from Bio import Entrez

    from agenticcre.annotations import gene_coords

    monkeypatch.setattr(gene_coords, "configure_entrez", lambda: Entrez)
    monkeypatch.setattr(gene_coords, "throttle_entrez", lambda *a, **k: None)
    monkeypatch.setenv("AGENTICCRE_ENTREZ_TIMEOUT", "0.75")
    monkeypatch.setattr(Entrez, "sleep_between_tries", 0, raising=False)
    attempts = _count_urlopen_attempts(monkeypatch, Entrez)

    # 0.75 s per attempt, at most Entrez.max_tries attempts, no sleep between.
    budget = 0.75 * (Entrez.max_tries + 1)
    with _stalled_server() as port:
        with pytest.raises(OSError):
            _within(budget, lambda: gene_coords.entrez_request(Entrez._open, _entrez_get(port)))

    assert attempts["count"] == 1, (
        "the header-phase timeout was retried; the worst case is not one bound"
    )


def test_bound_bites_on_the_deferred_body_read(monkeypatch: pytest.MonkeyPatch) -> None:
    """The stall that killed an earlier run: headers arrive, the body never does.

    ``entrez_request`` has already returned by then -- ncbi_rfe.py:81-83 reads
    the handle afterwards through ``SeqIO.read``. The bound has to be on the
    socket, so it survives the return.
    """
    pytest.importorskip("Bio")
    from Bio import Entrez

    from agenticcre.annotations import gene_coords

    monkeypatch.setattr(gene_coords, "configure_entrez", lambda: Entrez)
    monkeypatch.setattr(gene_coords, "throttle_entrez", lambda *a, **k: None)
    monkeypatch.setenv("AGENTICCRE_ENTREZ_TIMEOUT", "0.75")
    monkeypatch.setattr(Entrez, "sleep_between_tries", 0, raising=False)

    headers = (
        b"HTTP/1.1 200 OK\r\n"
        b"Content-Type: text/plain; charset=UTF-8\r\n"
        b"Content-Length: 4096\r\n"
        b"\r\n"
    )
    attempts = _count_urlopen_attempts(monkeypatch, Entrez)
    with _stalled_server(headers=headers) as port:
        handle, _ = _within(
            5.0, lambda: gene_coords.entrez_request(Entrez._open, _entrez_get(port))
        )
        # A bare socket timeout on the read is NOT wrapped in URLError, so
        # Bio.Entrez._open never sees it and never retries: one attempt, one
        # bound of 0.75 s.
        with pytest.raises(OSError):
            _within(5.0, handle.read)

    assert attempts["count"] == 1


# --------------------------------------------------------------------------- #
# E. principal-review addendum: the reason must name the exception type
# --------------------------------------------------------------------------- #
def test_failure_reason_names_the_exception_type(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A bare ``str(exc)`` is unactionable for what this broad except catches.

    ``fetch_known_cres`` now wraps each source in ``except Exception``, so a bug
    in a parser arrives on the same path as a network fault.
    ``KeyError("chrom")`` stringifies to ``"'chrom'"``, which named neither the
    fault nor its kind: the note read ``ncbi_rfe: 'chrom'``. The benchmark triage
    asked for a loud, actionable failure, and a message the agent cannot act on
    fails that whether or not it is loud.
    """
    from agenticcre import annotations
    from agenticcre.annotations import encode_screen, gene_coords, ncbi_rfe

    monkeypatch.setattr(
        encode_screen,
        "fetch_encode_screen_cres",
        lambda **k: (_ for _ in ()).throw(KeyError("chrom")),
    )
    monkeypatch.setattr(ncbi_rfe, "fetch_ncbi_rfe_cres", lambda **k: _one_row_ncbi_frame())
    monkeypatch.setattr(gene_coords, "resolve_gene_window", lambda *a, **k: _window())

    df = annotations.fetch_known_cres("TNNT2", "human")

    reason = str(df.attrs["source_errors"])
    assert "KeyError" in reason, f"the exception type is not named: {reason!r}"
    assert "chrom" in reason


def test_failure_reason_does_not_double_label_a_named_type() -> None:
    """It must not turn 'RuntimeError: x' into 'RuntimeError: RuntimeError: x'."""
    from agenticcre.annotations import _failure_reason

    assert _failure_reason(RuntimeError("RuntimeError: already named"), 700) == (
        "RuntimeError: already named"
    )
    # A bare exception with no message keeps just the type, not "X: X".
    assert _failure_reason(RuntimeError(), 700) == "RuntimeError"
