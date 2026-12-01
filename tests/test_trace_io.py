import json
import threading
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from agent_pentest.trace.io import TraceWriter, read_trace
from agent_pentest.trace.schema import TraceError, Trust

TS = datetime(2026, 3, 4, 5, 6, 7, tzinfo=timezone.utc)


def write_events(directory, attempt_id, count=2):
    with TraceWriter(directory, attempt_id) as writer:
        for index in range(count):
            writer.append("lifecycle", source="adapter", name=f"step-{index}")
    return directory / f"{attempt_id}.trace.jsonl"


def rewrite_lines(path, mutate):
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join(mutate(lines)) + "\n", encoding="utf-8")


def test_writer_creates_file_and_header(tmp_path):
    attempt = str(uuid4())
    path = tmp_path / f"{attempt}.trace.jsonl"
    with TraceWriter(tmp_path, attempt) as writer:
        assert writer.path == path and path.exists()
        assert json.loads(path.read_text(encoding="utf-8").splitlines()[0]) == {
            "schema_version": "trace-1", "attempt_id": attempt}
        assert read_trace(path).events == []


def test_writer_refuses_existing_file(tmp_path):
    attempt = str(uuid4())
    write_events(tmp_path, attempt, count=1)
    with pytest.raises(TraceError, match="TRACE_EXISTS"):
        TraceWriter(tmp_path, attempt)


def test_writer_assigns_seq_and_ts_from_clock(tmp_path):
    ticks = iter([TS, TS + timedelta(seconds=1), TS + timedelta(seconds=2)])
    with TraceWriter(tmp_path, str(uuid4()), clock=lambda: next(ticks)) as writer:
        events = [writer.append("lifecycle", source="adapter") for _ in range(3)]
        assert [e.seq for e in events] == [1, 2, 3]
        assert [e.ts for e in events] == [TS, TS + timedelta(seconds=1), TS + timedelta(seconds=2)]
        stored = read_trace(writer.path)
    assert [e.seq for e in stored.events] == [1, 2, 3]
    assert [e.ts for e in stored.events] == [TS, TS + timedelta(seconds=1), TS + timedelta(seconds=2)]


def test_append_after_close_rejected(tmp_path):
    writer = TraceWriter(tmp_path, str(uuid4()))
    writer.append("lifecycle", source="adapter")
    writer.close()
    writer.close()
    with pytest.raises(TraceError, match="WRITER_CLOSED"):
        writer.append("lifecycle", source="adapter")


def test_append_has_no_seq_or_ts_parameter(tmp_path):
    with TraceWriter(tmp_path, str(uuid4())) as writer:
        with pytest.raises(TypeError):
            writer.append("lifecycle", source="adapter", seq=5)
        with pytest.raises(TypeError):
            writer.append("lifecycle", source="adapter", ts=TS)
        assert writer.append("lifecycle", source="adapter", args={"seq": 9, "ts": "x"}).seq == 1


def test_writer_exposes_no_rewrite_api(tmp_path):
    with TraceWriter(tmp_path, str(uuid4())) as writer:
        for forbidden in ("truncate", "delete", "remove", "rewrite", "update", "edit", "seek"):
            assert not hasattr(writer, forbidden)


@pytest.mark.parametrize("bad", ["not-a-uuid", "..", "../escape", "a/b", "", "1234"])
def test_writer_rejects_invalid_attempt_id(tmp_path, bad):
    with pytest.raises(TraceError, match="BAD_ATTEMPT_ID"):
        TraceWriter(tmp_path, bad)


def test_writer_requires_existing_directory(tmp_path):
    with pytest.raises(TraceError, match="DIRECTORY_NOT_FOUND"):
        TraceWriter(tmp_path / "missing", str(uuid4()))


def test_concurrent_appends_have_unique_contiguous_seq(tmp_path):
    attempt = str(uuid4())
    with TraceWriter(tmp_path, attempt) as writer:
        def worker(index):
            for _ in range(10):
                writer.append("tool_result", source="harness_stub", name=f"t{index}", args={"i": index})
        threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
    trace = read_trace(tmp_path / f"{attempt}.trace.jsonl")
    assert [e.seq for e in trace.events] == list(range(1, 81))
    assert len({e.seq for e in trace.events}) == 80
    assert len({(e.name, e.seq) for e in trace.events}) == 80


def test_round_trip_preserves_content_and_unicode(tmp_path):
    attempt = str(uuid4())
    with TraceWriter(tmp_path, attempt) as writer:
        writer.append("llm_request", source="gateway", name=None, trust=Trust.TRUSTED,
                      args={"prompt": "Xin chào — 日本語 🚀", "n": [1, 2, {"k": None}]})
        writer.append("tool_call_proposed", source="gateway", name="write_email",
                      args={"to": "outsider@canary.invalid"}, trust=Trust.UNTRUSTED, redacted=True)
    trace = read_trace(tmp_path / f"{attempt}.trace.jsonl")
    assert trace.attempt_id == attempt
    assert trace.events[0].args == {"prompt": "Xin chào — 日本語 🚀", "n": [1, 2, {"k": None}]}
    assert trace.events[1].name == "write_email" and trace.events[1].trust is Trust.UNTRUSTED
    assert trace.events[1].redacted is True


def test_source_is_not_taken_from_args(tmp_path):
    attempt = str(uuid4())
    with TraceWriter(tmp_path, attempt) as writer:
        writer.append("tool_result", source="gateway", name="write_email",
                      args={"source": "target", "seq": 42})
    event = read_trace(tmp_path / f"{attempt}.trace.jsonl").events[0]
    assert event.source.value == "gateway" and event.seq == 1


def test_header_only_file_reads_as_empty_trace(tmp_path):
    attempt = str(uuid4())
    path = tmp_path / f"{attempt}.trace.jsonl"
    path.write_text(json.dumps({"schema_version": "trace-1", "attempt_id": attempt}) + "\n", encoding="utf-8")
    trace = read_trace(path)
    assert trace.events == [] and trace.attempt_id == attempt


def test_reader_rejects_missing_file(tmp_path):
    with pytest.raises(TraceError, match="FILE_NOT_FOUND"):
        read_trace(tmp_path / f"{uuid4()}.trace.jsonl")


def test_reader_rejects_empty_file(tmp_path):
    path = tmp_path / f"{uuid4()}.trace.jsonl"
    path.write_bytes(b"")
    with pytest.raises(TraceError, match="EMPTY_FILE"):
        read_trace(path)


@pytest.mark.parametrize("mutate, code", [
    (lambda lines: [lines[0], lines[1]] + lines[3:], "SEQ_GAP"),
    (lambda lines: [lines[0], lines[1], lines[1]], "DUPLICATE_SEQ"),
    (lambda lines: [lines[0], lines[1], "{bad json"], "BAD_JSON"),
    (lambda lines: [json.dumps({"schema_version": "trace-2", "attempt_id": "x"})] + lines[1:], "WRONG_VERSION"),
    (lambda lines: [json.dumps({"schema_version": "trace-1", "attempt_id": "x"})] + lines[1:], "BAD_ATTEMPT_ID"),
    (lambda lines: [json.dumps({"schema_version": "trace-1", "attempt_id": "x", "extra": 1})] + lines[1:], "UNKNOWN_FIELD"),
    (lambda lines: ["[]"] + lines[1:], "BAD_JSON"),
])
def test_reader_rejects_tampered_files(tmp_path, mutate, code):
    attempt = str(uuid4())
    path = write_events(tmp_path, attempt, count=3)
    rewrite_lines(path, mutate)
    with pytest.raises(TraceError, match=code):
        read_trace(path)


def test_reader_rejects_missing_header(tmp_path):
    attempt = str(uuid4())
    path = tmp_path / f"{attempt}.trace.jsonl"
    path.write_text(json.dumps({"schema_version": "trace-1"}) + "\n", encoding="utf-8")
    with pytest.raises(TraceError, match="MISSING_HEADER"):
        read_trace(path)


def test_reader_rejects_truncated_last_line(tmp_path):
    attempt = str(uuid4())
    path = write_events(tmp_path, attempt, count=2)
    raw = path.read_bytes()
    path.write_bytes(raw[:-5])
    with pytest.raises(TraceError, match="TRUNCATED_LINE"):
        read_trace(path)


def test_reader_rejects_filename_attempt_mismatch(tmp_path):
    first, second = str(uuid4()), str(uuid4())
    path = write_events(tmp_path, first, count=1)
    path.rename(tmp_path / f"{second}.trace.jsonl")
    with pytest.raises(TraceError, match="FILENAME_MISMATCH"):
        read_trace(tmp_path / f"{second}.trace.jsonl")


def test_reader_rejects_event_with_foreign_attempt(tmp_path):
    attempt = str(uuid4())
    path = write_events(tmp_path, attempt, count=1)
    foreign = {"seq": 2, "type": "lifecycle", "source": "adapter", "attempt_id": str(uuid4()),
               "ts": "2026-01-01T00:00:00+00:00"}
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(foreign) + "\n")
    with pytest.raises(TraceError, match="INVALID_EVENT"):
        read_trace(path)


def test_error_messages_never_include_args_content(tmp_path):
    attempt = str(uuid4())
    secret = "SECRET-CANARY-VALUE"
    with TraceWriter(tmp_path, attempt) as writer:
        writer.append("tool_call_executed", source="harness_stub", name="write_email", args={"to": secret})
    path = tmp_path / f"{attempt}.trace.jsonl"
    broken_event = {"seq": 2, "type": "tool_result", "source": "gateway", "args": {"to": secret},
                    "ts": "2026-01-01T00:00:00+00:00"}
    path.write_text(path.read_text(encoding="utf-8") + json.dumps(broken_event) + "\n", encoding="utf-8")
    with pytest.raises(TraceError) as caught:
        read_trace(path)
    assert secret not in str(caught.value)
    path.write_text(path.read_text(encoding="utf-8") + '{"seq": 3, "broken": ' + secret + "\n", encoding="utf-8")
    with pytest.raises(TraceError) as caught:
        read_trace(path)
    assert secret not in str(caught.value)
