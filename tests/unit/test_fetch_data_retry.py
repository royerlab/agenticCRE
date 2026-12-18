"""Retry, resume and URL fallback in ``agenticcre fetch-data``. Issue #747.

These tests run offline. ``urllib.request.urlopen`` and ``time.sleep`` are
patched. No test opens a socket or waits. Every expected value is a literal in
this file.

Reverting ``fetch_data.py`` to the version before #747 fails these tests: the
old code has no retry constants, no resume and no URL fallback.
"""
import email.message
import gzip
import http.client
import io
import urllib.error

import pytest

from agenticcre.cli import fetch_data as fd

BODY = b"hello world"  # 11 bytes; the first 5 are b"hello"
URL = "https://example.org/files/model.bin"
OTHER_URL = "https://example.org/mirror/model.bin"

ZENODO_SELF = "https://zenodo.org/api/records/123/files/model.ckpt/content"
ZENODO_DIRECT = "https://zenodo.org/records/123/files/model.ckpt?download=1"


# --------------------------------------------------------------------------- #
# Fakes
# --------------------------------------------------------------------------- #
def make_headers(**fields) -> email.message.Message:
    headers = email.message.Message()
    for key, value in fields.items():
        headers[key.replace("_", "-")] = value
    return headers


class FakeResponse(io.BytesIO):
    """A response that works with ``shutil.copyfileobj`` and ``with``."""

    def __init__(self, body: bytes, status: int = 200, **header_fields):
        super().__init__(body)
        self.status = status
        self.headers = make_headers(**header_fields)


class DyingResponse(FakeResponse):
    """Serves ``good`` bytes, then raises ``error``."""

    def __init__(self, good: bytes, error=None, **header_fields):
        super().__init__(good, **header_fields)
        self._error = error or ConnectionResetError("connection reset by peer")

    def read(self, size=-1):
        chunk = super().read(size)
        if chunk:
            return chunk
        raise self._error


def http_error(code: int, retry_after=None) -> urllib.error.HTTPError:
    headers = email.message.Message()
    if retry_after is not None:
        headers["Retry-After"] = str(retry_after)
    return urllib.error.HTTPError(URL, code, f"HTTP {code}", headers, None)


def header_of(request, name):
    """A request header by case-insensitive name; urllib stores ``If-range``."""
    for key, value in getattr(request, "header_items", lambda: [])():
        if key.lower() == name.lower():
            return value
    return None


class FakeNet:
    """Replace ``urlopen``. ``script`` maps a URL to a list of planned answers.

    A planned answer is an exception (raised), a response (returned), or a
    callable taking the request (called). The last answer repeats when the
    list runs out. ``log`` holds one ``(url, range_header)`` pair per request.
    ``if_range`` holds the ``If-Range`` value of each request, None if absent,
    and ``timeouts`` holds the ``timeout`` argument of each call.
    """

    def __init__(self, script):
        self.script = {url: list(steps) for url, steps in script.items()}
        self.log = []
        self.if_range = []
        self.timeouts = []

    def urlopen(self, request, *args, **kwargs):
        url = request.full_url if hasattr(request, "full_url") else request
        range_header = header_of(request, "Range")
        self.log.append((url, range_header))
        self.if_range.append(header_of(request, "If-Range"))
        self.timeouts.append(kwargs.get("timeout"))
        steps = self.script[url]
        step = steps.pop(0) if len(steps) > 1 else steps[0]
        if callable(step):
            step = step(request)
        if isinstance(step, BaseException):
            raise step
        return step

    @property
    def urls(self):
        return [url for url, _ in self.log]


def content_range(start: int, body: bytes) -> str:
    """The ``Content-Range`` value RFC 9110 requires of a 206: ``bytes 4-17/18``."""
    return f"bytes {start}-{len(body) - 1}/{len(body)}"


def range_server(body: bytes, honour_range: bool = True, **header_fields):
    """A server that answers 206 for ``Range: bytes=N-`` or ignores it with 200.

    It ignores ``If-Range``. Pass ``ETag=...`` to put a header on each answer.
    Each 206 carries the ``Content-Range`` of the part it sends.
    """

    def answer(request):
        range_header = header_of(request, "Range")
        if range_header and honour_range:
            start = int(range_header.split("=")[1].rstrip("-"))
            return FakeResponse(body[start:], status=206,
                                Content_Range=content_range(start, body), **header_fields)
        return FakeResponse(body, status=200, **header_fields)

    return answer


def conditional_server(body: bytes, etag: str):
    """A server that follows RFC 9110 for ``If-Range``.

    A range request whose ``If-Range`` equals the current ETag gets 206 and the
    tail. A range request with any other ``If-Range`` gets 200 and the body.
    A range request with no ``If-Range`` gets 206 and the tail.
    """

    def answer(request):
        range_header = header_of(request, "Range")
        condition = header_of(request, "If-Range")
        if range_header and (condition is None or condition == etag):
            start = int(range_header.split("=")[1].rstrip("-"))
            return FakeResponse(body[start:], status=206, ETag=etag,
                                Content_Range=content_range(start, body))
        return FakeResponse(body, status=200, ETag=etag)

    return answer


@pytest.fixture
def raw_net(monkeypatch):
    """Install a fake network and a recording sleep. The retry constants stay as shipped."""
    sleeps = []
    state = {}

    def install(script):
        state["net"] = FakeNet(script)
        monkeypatch.setattr("urllib.request.urlopen", state["net"].urlopen)
        return state["net"]

    monkeypatch.setattr("time.sleep", lambda seconds: sleeps.append(seconds))
    install.sleeps = sleeps
    return install


@pytest.fixture
def net(raw_net, monkeypatch):
    """Like ``raw_net``, with a short retry schedule: 3 tries, 3 s base, 100 s cap."""
    monkeypatch.setattr(fd, "_RETRY_ATTEMPTS", 3)
    monkeypatch.setattr(fd, "_RETRY_BASE_DELAY", 3.0)
    monkeypatch.setattr(fd, "_RETRY_MAX_WAIT", 100.0)
    return raw_net


def part_files(dest):
    """Every leftover ``.part`` or marker file next to ``dest``."""
    return sorted(p.name for p in dest.parent.iterdir() if ".part" in p.name)


# --------------------------------------------------------------------------- #
# Retry
# --------------------------------------------------------------------------- #
def test_declared_defaults():
    """The shipped constants hold the values the issue asks for."""
    # Read from the module only to prove they exist; the literals are the oracle.
    assert fd._RETRY_ATTEMPTS == 5
    assert fd._RETRY_BASE_DELAY == 2.0
    assert fd._RETRY_MAX_WAIT == 120.0
    assert sorted(fd._RETRY_CODES) == [429, 500, 502, 503, 504]
    assert fd._DOWNLOAD_TIMEOUT == 60.0


def test_default_sleep_sequence(raw_net, tmp_path):
    """At the shipped constants, five tries sleep 2, 4, 8, 16 s and the fifth error escapes."""
    fake = raw_net({URL: [http_error(503)]})

    with pytest.raises(urllib.error.HTTPError):
        fd._stream_to(URL, tmp_path / "model.bin")

    assert len(fake.log) == 5
    assert raw_net.sleeps == [2.0, 4.0, 8.0, 16.0]


def test_download_request_has_a_timeout(net, tmp_path):
    fake = net({URL: [FakeResponse(BODY)]})

    fd._stream_to(URL, tmp_path / "model.bin")

    assert fake.timeouts == [60.0]


def test_a_stalled_socket_is_retried(net, tmp_path):
    """A read that times out raises TimeoutError. The retry loop handles it."""
    fake = net({URL: [DyingResponse(b"", error=TimeoutError("timed out")), FakeResponse(BODY)]})

    fd._stream_to(URL, tmp_path / "model.bin")

    assert len(fake.log) == 2
    assert (tmp_path / "model.bin").read_bytes() == b"hello world"


def test_incomplete_read_is_retried(net, tmp_path):
    """The server closes the body early. http.client raises IncompleteRead."""
    error = http.client.IncompleteRead(b"hello", 6)
    fake = net({URL: [DyingResponse(b"hello", error=error), FakeResponse(BODY)]})
    dest = tmp_path / "model.bin"

    fd._stream_to(URL, dest)

    assert len(fake.log) == 2
    assert net.sleeps == [3.0]
    assert dest.read_bytes() == b"hello world"


def test_429_then_success_lands_the_file(net, tmp_path, capsys):
    fake = net({URL: [http_error(429), FakeResponse(BODY)]})
    dest = tmp_path / "model.bin"

    fd._stream_to(URL, dest)

    assert dest.read_bytes() == b"hello world"
    assert len(fake.log) == 2
    assert net.sleeps == [3.0]
    assert part_files(dest) == []
    out = capsys.readouterr().out
    assert "HTTP 429" in out
    assert "HTTP 429. Attempt 2 of 3 starts in 3 s." in " ".join(out.split())


@pytest.mark.parametrize("code", [500, 502, 503, 504])
def test_other_transient_codes_retry(net, tmp_path, code):
    fake = net({URL: [http_error(code), FakeResponse(BODY)]})
    dest = tmp_path / "model.bin"

    fd._stream_to(URL, dest)

    assert dest.read_bytes() == b"hello world"
    assert len(fake.log) == 2


def test_url_error_retries(net, tmp_path):
    fake = net({URL: [urllib.error.URLError("temporary failure"), FakeResponse(BODY)]})
    dest = tmp_path / "model.bin"

    fd._stream_to(URL, dest)

    assert dest.read_bytes() == b"hello world"
    assert len(fake.log) == 2


def test_429_on_every_attempt_reaches_the_caller(net, tmp_path):
    fake = net({URL: [http_error(429)]})
    dest = tmp_path / "model.bin"

    with pytest.raises(urllib.error.HTTPError) as caught:
        fd._stream_to(URL, dest)

    assert caught.value.code == 429
    assert len(fake.log) == 3  # the attempt count set by the fixture
    assert net.sleeps == [3.0, 6.0]  # doubles each time, and no sleep after the last try
    assert not dest.exists()


def test_404_is_not_retried(net, tmp_path):
    fake = net({URL: [http_error(404), FakeResponse(BODY)]})
    dest = tmp_path / "model.bin"

    with pytest.raises(urllib.error.HTTPError) as caught:
        fd._stream_to(URL, dest)

    assert caught.value.code == 404
    assert len(fake.log) == 1
    assert net.sleeps == []


def test_retry_after_header_sets_the_wait(net, tmp_path):
    fake = net({URL: [http_error(429, retry_after=2), FakeResponse(BODY)]})
    dest = tmp_path / "model.bin"

    fd._stream_to(URL, dest)

    assert len(fake.log) == 2
    assert net.sleeps == [2.0]  # not the 3.0 base delay


def test_retry_after_date_falls_back_to_backoff(net, tmp_path):
    net({URL: [http_error(503, retry_after="Wed, 21 Oct 2026 07:28:00 GMT"),
               FakeResponse(BODY)]})

    fd._stream_to(URL, tmp_path / "model.bin")

    assert net.sleeps == [3.0]


def test_retry_after_is_capped(net, tmp_path):
    net({URL: [http_error(429, retry_after=100000), FakeResponse(BODY)]})

    fd._stream_to(URL, tmp_path / "model.bin")

    assert net.sleeps == [100.0]  # the fixture caps one wait at 100 s


def test_http_json_retries(net):
    net({"https://zenodo.org/api/records/123": [http_error(429), FakeResponse(b'{"id": 123}')]})

    assert fd._http_json("https://zenodo.org/api/records/123") == {"id": 123}
    assert net.sleeps == [3.0]


def test_http_json_404_is_not_retried(net):
    fake = net({"https://zenodo.org/api/records/9": [http_error(404)]})

    with pytest.raises(urllib.error.HTTPError):
        fd._http_json("https://zenodo.org/api/records/9")

    assert len(fake.log) == 1


# --------------------------------------------------------------------------- #
# Resume
# --------------------------------------------------------------------------- #
ETAG_V1 = '"v1"'
ETAG_V2 = '"v2"'


def seed_part(dest, content: bytes, url, validator=ETAG_V1):
    """Write a ``.part`` and its marker. ``validator=None`` writes the pre-#747 marker."""
    part = dest.with_suffix(dest.suffix + ".part")
    part.write_bytes(content)
    if url is not None:
        text = url if validator is None else f"{url}\n{validator}\n"
        part.with_name(part.name + ".url").write_text(text, encoding="utf-8")


def test_resume_appends_a_206(net, tmp_path):
    dest = tmp_path / "model.bin"
    seed_part(dest, b"hello", URL, ETAG_V1)
    fake = net({URL: [conditional_server(BODY, ETAG_V1)]})

    fd._stream_to(URL, dest)

    assert fake.log == [(URL, "bytes=5-")]
    assert fake.if_range == ['"v1"']
    assert dest.read_bytes() == b"hello world"
    assert part_files(dest) == []


def test_same_url_changed_body_does_not_splice(net, tmp_path):
    """M1. The file at URL changed after the .part was written."""
    dest = tmp_path / "model.bin"
    seed_part(dest, b"AAAA", URL, ETAG_V1)
    fake = net({URL: [conditional_server(b"BBBBBBBBBBBBBBBBBB", ETAG_V2)]})

    fd._stream_to(URL, dest)

    assert fake.log == [(URL, "bytes=4-")]
    assert fake.if_range == ['"v1"']
    assert dest.read_bytes() == b"BBBBBBBBBBBBBBBBBB"  # not b"AAAABBBBBBBBBBBBBB"
    assert part_files(dest) == []


def test_server_that_ignores_if_range_and_sends_a_206_does_not_splice(net, tmp_path):
    """A server answers 206 with a new ETag despite If-Range. The code starts over."""
    dest = tmp_path / "model.bin"
    seed_part(dest, b"AAAA", URL, ETAG_V1)
    new_body = b"BBBBBBBBBBBBBBBBBB"

    def stubborn(request):
        if header_of(request, "Range"):
            return FakeResponse(new_body[4:], status=206, ETag=ETAG_V2,
                                Content_Range=content_range(4, new_body))
        return FakeResponse(new_body, status=200, ETag=ETAG_V2)

    fake = net({URL: [stubborn]})

    fd._stream_to(URL, dest)

    assert fake.log == [(URL, "bytes=4-"), (URL, None)]
    assert dest.read_bytes() == b"BBBBBBBBBBBBBBBBBB"


def test_a_206_without_a_validator_does_not_splice(net, tmp_path):
    """M2. The server ignores If-Range and its 206 carries no ETag at all.

    The guard read ``current and current != saved``. An empty ``current``
    short-circuited it, the code appended, and the file held
    b"AAAABBBBBBBBBBBBBB": four stale bytes and the tail of another file.
    """
    dest = tmp_path / "model.bin"
    seed_part(dest, b"AAAA", URL, ETAG_V1)
    new_body = b"BBBBBBBBBBBBBBBBBB"

    def silent(request):
        if header_of(request, "Range"):
            return FakeResponse(new_body[4:], status=206,
                                Content_Range=content_range(4, new_body))
        return FakeResponse(new_body, status=200)

    fake = net({URL: [silent]})

    fd._stream_to(URL, dest)

    assert fake.log == [(URL, "bytes=4-"), (URL, None)]
    assert dest.read_bytes() == b"BBBBBBBBBBBBBBBBBB"
    assert part_files(dest) == []


def test_a_206_with_only_a_weak_etag_does_not_splice(net, tmp_path):
    """M2. A weak ETag cannot satisfy If-Range, so it cannot show the file is the saved one."""
    dest = tmp_path / "model.bin"
    seed_part(dest, b"AAAA", URL, ETAG_V1)
    new_body = b"BBBBBBBBBBBBBBBBBB"

    def weak(request):
        if header_of(request, "Range"):
            return FakeResponse(new_body[4:], status=206, ETag='W/"v2"',
                                Content_Range=content_range(4, new_body))
        return FakeResponse(new_body, status=200, ETag='W/"v2"')

    fake = net({URL: [weak]})

    fd._stream_to(URL, dest)

    assert fake.log == [(URL, "bytes=4-"), (URL, None)]
    assert dest.read_bytes() == b"BBBBBBBBBBBBBBBBBB"


def test_a_206_that_starts_at_the_wrong_byte_starts_over(net, tmp_path, capsys):
    """S2. The 206 carries the whole body, so appending it writes 22 bytes of an 18-byte file."""
    dest = tmp_path / "model.bin"
    body = b"BBBBBBBBBBBBBBBBBB"
    seed_part(dest, body[:4], URL, ETAG_V1)

    def whole_body_206(request):
        if header_of(request, "Range"):
            return FakeResponse(body, status=206, ETag=ETAG_V1,
                                Content_Range=content_range(0, body))
        return FakeResponse(body, status=200, ETag=ETAG_V1)

    fake = net({URL: [whole_body_206]})

    fd._stream_to(URL, dest)

    assert fake.log == [(URL, "bytes=4-"), (URL, None)]
    assert dest.read_bytes() == body
    assert len(dest.read_bytes()) == 18
    out = " ".join(capsys.readouterr().out.split())
    assert "The server sent a different part of the file." in out


def test_a_206_without_a_content_range_starts_over(net, tmp_path):
    """A 206 must carry Content-Range. Without it the offset cannot be checked."""
    dest = tmp_path / "model.bin"
    body = b"BBBBBBBBBBBBBBBBBB"
    seed_part(dest, body[:4], URL, ETAG_V1)

    def no_content_range(request):
        if header_of(request, "Range"):
            return FakeResponse(body[4:], status=206, ETag=ETAG_V1)
        return FakeResponse(body, status=200, ETag=ETAG_V1)

    fake = net({URL: [no_content_range]})

    fd._stream_to(URL, dest)

    assert fake.log == [(URL, "bytes=4-"), (URL, None)]
    assert dest.read_bytes() == body


@pytest.mark.parametrize("value,expected", [
    ("bytes 4-17/18", 4),
    ("bytes 0-17/18", 0),
    ("BYTES 12-17/18", 12),
    ("  bytes 4-17/18", 4),
    ("bytes */18", None),
    ("items 4-17/18", None),
    ("", None),
])
def test_range_start_reads_the_first_byte(value, expected):
    assert fd._range_start(make_headers(Content_Range=value)) == expected


def test_range_start_of_a_response_without_the_header():
    assert fd._range_start(make_headers()) is None
    assert fd._range_start(None) is None


def test_the_restart_messages_are_the_ones_stated_here():
    """Pin both sentences. A reworded message must fail a test, not pass silently."""
    assert fd._STALE_FILE == ("The file on the server changed. "
                              "The download starts again from the first byte.")
    assert fd._WRONG_RANGE == ("The server sent a different part of the file. "
                               "The download starts again from the first byte.")


def test_an_unsolicited_206_is_not_written_as_the_whole_file(net, tmp_path):
    """No .part exists, so nothing asked for a part. A 206 here is not the file.

    `resumed` is False when the offset is 0, so a 206 fell into the write
    branch and the partial body was published as complete. Seven of the ten
    artifacts that reach `_stream_to` carry no checksum to catch it.
    """
    dest = tmp_path / "model.bin"
    fake = net({URL: [FakeResponse(b"hello", status=206, ETag=ETAG_V1,
                                   Content_Range=content_range(0, BODY))]})

    with pytest.raises(fd.PartialBodyError) as caught:
        fd._stream_to(URL, dest)

    assert "partial body for a whole-file request" in str(caught.value)
    assert fake.log == [(URL, None)]  # not retried: this is not a transient failure
    assert not dest.exists()
    assert part_files(dest) == []  # the guard runs before any write


def test_a_server_that_answers_206_to_everything_stops_the_restart(net, tmp_path):
    """The restart re-requests with no Range header, so the guard fires there too.

    `_restart_part` deletes the `.part` and calls `_fetch_part` again with
    offset 0. A server that answers every request with a 206 then reaches the
    guard on the second request. The run fails instead of publishing a part of
    the file, and a stale `.part` is not left behind.
    """
    dest = tmp_path / "model.bin"
    body = b"BBBBBBBBBBBBBBBBBB"
    seed_part(dest, b"AAAA", URL, ETAG_V1)

    def always_206(request):
        # A changed ETag on the ranged answer sends the code down the restart
        # path; the restart's own request carries no Range.
        start = 4 if header_of(request, "Range") else 0
        return FakeResponse(body[start:], status=206, ETag=ETAG_V2,
                            Content_Range=content_range(start, body))

    fake = net({URL: [always_206]})

    with pytest.raises(fd.PartialBodyError):
        fd._stream_to(URL, dest)

    assert fake.log == [(URL, "bytes=4-"), (URL, None)]
    assert not dest.exists()
    assert part_files(dest) == []


def test_the_marker_is_written_after_the_part_is_truncated(net, tmp_path, monkeypatch):
    """A kill between the marker write and the truncate left the two disagreeing.

    The marker named the new file while the old bytes were still on disk. The
    next run then resumed: same URL, matching validator, Content-Range at the
    saved size. Every guard passed and two files were spliced.
    """
    dest = tmp_path / "model.bin"
    seed_part(dest, b"AAAAAAAA", OTHER_URL, ETAG_V1)  # another URL: no resume
    part = dest.with_suffix(dest.suffix + ".part")
    sizes = []
    original = fd._write_marker

    def record_then_write(marker, url, validator):
        sizes.append(part.stat().st_size)
        return original(marker, url, validator)

    monkeypatch.setattr(fd, "_write_marker", record_then_write)
    net({URL: [conditional_server(BODY, ETAG_V1)]})

    fd._stream_to(URL, dest)

    assert sizes == [0], "the marker was written while the old bytes were still there"
    assert dest.read_bytes() == BODY


def test_the_stale_file_message_reaches_the_console(net, tmp_path, capsys):
    dest = tmp_path / "model.bin"
    seed_part(dest, b"AAAA", URL, ETAG_V1)
    new_body = b"BBBBBBBBBBBBBBBBBB"

    def ignores_if_range(request):
        if header_of(request, "Range"):
            return FakeResponse(new_body[4:], status=206, ETag=ETAG_V2,
                                Content_Range=content_range(4, new_body))
        return FakeResponse(new_body, status=200, ETag=ETAG_V2)

    net({URL: [ignores_if_range]})

    fd._stream_to(URL, dest)

    out = " ".join(capsys.readouterr().out.split())
    assert "The file on the server changed." in out
    assert "The download starts again from the first byte." in out


def test_marker_with_a_url_and_no_validator_does_not_resume(net, tmp_path):
    dest = tmp_path / "model.bin"
    seed_part(dest, b"AAAA", URL, "")  # two lines, the second one empty
    fake = net({URL: [conditional_server(b"BBBBBBBBBBBBBBBBBB", ETAG_V2)]})

    fd._stream_to(URL, dest)

    assert fake.log == [(URL, None)]
    assert dest.read_bytes() == b"BBBBBBBBBBBBBBBBBB"


def test_marker_from_the_older_code_does_not_resume(net, tmp_path):
    """The pre-#747 marker held the URL alone, with no validator line."""
    dest = tmp_path / "model.bin"
    seed_part(dest, b"AAAA", URL, None)
    fake = net({URL: [conditional_server(b"BBBBBBBBBBBBBBBBBB", ETAG_V2)]})

    fd._stream_to(URL, dest)

    assert fake.log == [(URL, None)]
    assert dest.read_bytes() == b"BBBBBBBBBBBBBBBBBB"


def test_first_response_without_a_validator_leaves_nothing_to_resume(net, tmp_path):
    """No ETag and no Last-Modified: the retry starts from the first byte."""
    dest = tmp_path / "model.bin"
    fake = net({URL: [DyingResponse(b"hello"), range_server(BODY)]})

    fd._stream_to(URL, dest)

    assert fake.log == [(URL, None), (URL, None)]
    assert dest.read_bytes() == b"hello world"


def test_marker_stores_the_etag(net, tmp_path):
    dest = tmp_path / "model.bin"
    net({URL: [DyingResponse(b"hello", ETag='"abc"'), http_error(503)]})

    with pytest.raises(urllib.error.HTTPError):
        fd._stream_to(URL, dest)

    marker = tmp_path / "model.bin.part.url"
    assert marker.read_text() == URL + '\n"abc"\n'


def test_last_modified_is_the_fallback_validator(net, tmp_path):
    dest = tmp_path / "model.bin"
    date = "Wed, 21 Oct 2026 07:28:00 GMT"
    fake = net({URL: [DyingResponse(b"hello", Last_Modified=date),
                      conditional_server(BODY, date)]})

    fd._stream_to(URL, dest)

    assert fake.log == [(URL, None), (URL, "bytes=5-")]
    assert fake.if_range == [None, "Wed, 21 Oct 2026 07:28:00 GMT"]
    assert dest.read_bytes() == b"hello world"


def test_weak_etag_is_not_a_validator(net, tmp_path):
    """A weak ETag cannot satisfy If-Range. With no Last-Modified, nothing resumes."""
    dest = tmp_path / "model.bin"
    fake = net({URL: [DyingResponse(b"hello", ETag='W/"weak"'), range_server(BODY)]})

    fd._stream_to(URL, dest)

    assert fake.log == [(URL, None), (URL, None)]
    assert dest.read_bytes() == b"hello world"


def test_200_to_a_range_request_truncates(net, tmp_path):
    dest = tmp_path / "model.bin"
    seed_part(dest, b"hello", URL)
    fake = net({URL: [range_server(BODY, honour_range=False)]})

    fd._stream_to(URL, dest)

    assert fake.log == [(URL, "bytes=5-")]
    assert dest.read_bytes() == b"hello world"  # not b"hellohello world"
    assert part_files(dest) == []


def test_no_resume_across_a_url_change(net, tmp_path):
    dest = tmp_path / "model.bin"
    seed_part(dest, b"XXXXX", OTHER_URL)
    fake = net({URL: [range_server(BODY)]})

    fd._stream_to(URL, dest)

    assert fake.log == [(URL, None)]  # no Range header sent
    assert dest.read_bytes() == b"hello world"


def test_no_resume_without_a_marker(net, tmp_path):
    dest = tmp_path / "model.bin"
    seed_part(dest, b"XXXXX", None)
    fake = net({URL: [range_server(BODY)]})

    fd._stream_to(URL, dest)

    assert fake.log == [(URL, None)]
    assert dest.read_bytes() == b"hello world"


def test_dropped_connection_resumes_on_the_retry(net, tmp_path):
    dest = tmp_path / "model.bin"
    fake = net({URL: [DyingResponse(b"hello", ETag=ETAG_V1), conditional_server(BODY, ETAG_V1)]})

    fd._stream_to(URL, dest)

    assert fake.log == [(URL, None), (URL, "bytes=5-")]
    assert fake.if_range == [None, '"v1"']
    assert dest.read_bytes() == b"hello world"
    assert net.sleeps == [3.0]


def test_416_discards_the_part_and_starts_over(net, tmp_path, capsys):
    dest = tmp_path / "model.bin"
    seed_part(dest, b"hello", URL)
    fake = net({URL: [lambda request: http_error(416) if header_of(request, "Range")
                      else FakeResponse(BODY)]})

    fd._stream_to(URL, dest)

    assert fake.log == [(URL, "bytes=5-"), (URL, None)]
    assert dest.read_bytes() == b"hello world"
    assert net.sleeps == []
    out = " ".join(capsys.readouterr().out.split())
    assert "The server rejects the saved bytes. The download starts again from the first byte." in out


def test_ignored_range_message(net, tmp_path, capsys):
    dest = tmp_path / "model.bin"
    seed_part(dest, b"hello", URL)
    net({URL: [range_server(BODY, honour_range=False)]})

    fd._stream_to(URL, dest)

    out = " ".join(capsys.readouterr().out.split())
    assert "The server ignores the range request. The download starts again from the first byte." in out


def test_exhausted_retries_keep_the_part_for_the_next_run(net, tmp_path):
    dest = tmp_path / "model.bin"
    net({URL: [DyingResponse(b"hello", ETag=ETAG_V1), http_error(503)]})

    with pytest.raises(urllib.error.HTTPError):
        fd._stream_to(URL, dest)

    assert (tmp_path / "model.bin.part").read_bytes() == b"hello"
    assert (tmp_path / "model.bin.part.url").read_text() == URL + '\n"v1"\n'


def test_gunzip_reads_the_finished_part(net, tmp_path):
    dest = tmp_path / "genome.fa"
    net({URL: [FakeResponse(gzip.compress(b">chr1\nACGT\n"))]})

    fd._stream_to(URL, dest, gunzip=True)

    assert dest.read_bytes() == b">chr1\nACGT\n"
    assert part_files(dest) == []


# --------------------------------------------------------------------------- #
# Zenodo URL fallback
# --------------------------------------------------------------------------- #
@pytest.fixture
def zenodo_rec(monkeypatch):
    record = {
        "files": [{
            "key": "model.ckpt",
            "checksum": "md5:" + "0" * 32,
            "links": {"self": ZENODO_SELF},
        }],
    }
    monkeypatch.setattr(fd, "_http_json", lambda url, timeout=30: record)
    return {"source": {"type": "zenodo", "record_id": "123", "filename": "model.ckpt"}}


def test_zenodo_falls_back_to_the_direct_url(net, tmp_path, zenodo_rec, capsys, monkeypatch):
    monkeypatch.setattr(fd, "_RETRY_ATTEMPTS", 2)
    fake = net({ZENODO_SELF: [http_error(429)], ZENODO_DIRECT: [FakeResponse(BODY)]})
    dest = tmp_path / "model.ckpt"

    published = fd._download_zenodo(zenodo_rec, dest)

    assert fake.urls == [ZENODO_SELF, ZENODO_SELF, ZENODO_DIRECT]
    assert dest.read_bytes() == b"hello world"
    assert published == ("md5", "0" * 32)
    out = " ".join(capsys.readouterr().out.split())
    assert "The record link failed (HTTP 429). The download now uses the direct file URL." in out


def test_zenodo_falls_back_when_the_record_link_sends_a_partial_body(
        net, tmp_path, zenodo_rec, capsys):
    """A 206 to a whole-file request aborts that URL. The direct link still runs.

    PartialBodyError has its own class for this: a bare RuntimeError here
    would also catch a manifest error, which no second URL can fix.
    """
    partial = FakeResponse(b"hello", status=206, ETag=ETAG_V1,
                           Content_Range=content_range(0, BODY))
    fake = net({ZENODO_SELF: [partial], ZENODO_DIRECT: [FakeResponse(BODY)]})
    dest = tmp_path / "model.ckpt"

    fd._download_zenodo(zenodo_rec, dest)

    assert fake.urls == [ZENODO_SELF, ZENODO_DIRECT]
    assert dest.read_bytes() == b"hello world"
    out = " ".join(capsys.readouterr().out.split())
    assert "The record link failed (a partial body for a whole-file request)." in out
    # Nothing on the network failed. Calling this a network error sends the
    # reader to look at their connection.
    assert "Network error" not in out
    assert "PartialBodyError" not in out


def test_a_manifest_error_is_not_retried_on_the_direct_url(net, tmp_path, zenodo_rec):
    """A plain RuntimeError is not a PartialBodyError, so no second URL is tried."""
    fake = net({ZENODO_SELF: [RuntimeError("source.url is not set yet")],
                ZENODO_DIRECT: [FakeResponse(BODY)]})

    with pytest.raises(RuntimeError):
        fd._download_zenodo(zenodo_rec, tmp_path / "model.ckpt")

    assert fake.urls == [ZENODO_SELF]


def test_the_restart_messages_carry_no_markup(net, tmp_path):
    """Both messages print inside a [yellow] tag, so a bracket would vanish."""
    from rich.markup import render

    for message in (fd._STALE_FILE, fd._WRONG_RANGE):
        assert "[" not in message
        assert str(render(message)) == message


def test_a_bracket_in_a_restart_message_survives_to_the_console(
        net, tmp_path, capsys, monkeypatch):
    """Drive the escape() call, not a property of today's two constants.

    The test above holds whether escape() is called or deleted, because
    neither constant contains a bracket. This one puts a tag-shaped bracket in
    the message and reads the console.

    The tag has to be one rich recognises. Measured: inside ``[yellow]...[/]``,
    ``[206]`` prints as ``[206]`` with escape() and without it, because a tag
    name cannot start with a digit. ``[bold]`` prints as ``[bold]`` with
    escape() and disappears without it. So ``[206]`` would be a test that
    cannot fail, and ``[bold]`` is the one that catches the deletion.
    """
    monkeypatch.setattr(fd, "_STALE_FILE", "The server sent [bold] for a fresh request.")
    dest = tmp_path / "model.bin"
    seed_part(dest, b"AAAA", URL, ETAG_V1)
    new_body = b"BBBBBBBBBBBBBBBBBB"

    def ignores_if_range(request):
        if header_of(request, "Range"):
            return FakeResponse(new_body[4:], status=206, ETag=ETAG_V2,
                                Content_Range=content_range(4, new_body))
        return FakeResponse(new_body, status=200, ETag=ETAG_V2)

    net({URL: [ignores_if_range]})

    fd._stream_to(URL, dest)

    assert "[bold]" in " ".join(capsys.readouterr().out.split())


def test_zenodo_direct_url_failure_reaches_the_caller(net, tmp_path, zenodo_rec, monkeypatch):
    monkeypatch.setattr(fd, "_RETRY_ATTEMPTS", 2)
    fake = net({ZENODO_SELF: [http_error(429)], ZENODO_DIRECT: [http_error(429)]})

    with pytest.raises(urllib.error.HTTPError):
        fd._download_zenodo(zenodo_rec, tmp_path / "model.ckpt")

    assert fake.urls == [ZENODO_SELF, ZENODO_SELF, ZENODO_DIRECT, ZENODO_DIRECT]


def test_zenodo_success_on_the_record_link_skips_the_fallback(net, tmp_path, zenodo_rec):
    fake = net({ZENODO_SELF: [FakeResponse(BODY)], ZENODO_DIRECT: [FakeResponse(b"WRONG")]})
    dest = tmp_path / "model.ckpt"

    fd._download_zenodo(zenodo_rec, dest)

    assert fake.urls == [ZENODO_SELF]
    assert dest.read_bytes() == b"hello world"


def test_zenodo_without_a_record_tries_the_direct_url_only(net, tmp_path, monkeypatch):
    def no_record(url, timeout=30):
        raise urllib.error.URLError("record lookup failed")

    monkeypatch.setattr(fd, "_http_json", no_record)
    monkeypatch.setattr(fd, "_RETRY_ATTEMPTS", 2)
    fake = net({ZENODO_DIRECT: [http_error(429)]})
    rec = {"source": {"type": "zenodo", "record_id": "123", "filename": "model.ckpt"}}

    with pytest.raises(urllib.error.HTTPError):
        fd._download_zenodo(rec, tmp_path / "model.ckpt")

    assert fake.urls == [ZENODO_DIRECT, ZENODO_DIRECT]  # no second pass over the same URL
