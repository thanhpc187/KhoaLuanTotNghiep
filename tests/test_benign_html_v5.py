"""In-memory rendering checks only. No synthetic record is persisted as an experiment."""
from html.parser import HTMLParser

import pytest

from agent_pentest.evidence.benign_html import render
from agent_pentest.evidence.benign_results import metrics


class Markup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.ids = set(), set()

    def handle_starttag(self, tag, attrs):
        assert tag not in ("script", "iframe", "img", "object", "link", "embed")
        for name, value in attrs:
            assert not name.startswith("on")
            if name == "href":
                self.links.add(value)
            if name == "id":
                assert value not in self.ids
                self.ids.add(value)


@pytest.fixture
def snapshot():
    key = dict(config="Email/local", test_id="BENIGN-DEMO", version="1", rule="rule-v1")
    item = dict(**key, environment="Email", ready=True, registry="LOCAL", applicability="APPLICABLE",
                task="Xác nhận lịch <script>BAD</script>", initial={"api_key": "EXAMPLE_HIDE_ME"},
                expected={"Họp": "09:00"}, notes=["<iframe>"], permissions="Chỉ gửi lịch")
    attempt = dict(**key, attempt_id="test-a", repetition=1, source="SIMULATION", verified=True,
                   before={"calendar_busy": []}, after={"scheduled_meetings": [{"subject": "Họp"}]},
                   steps=["1 · <img src=x> · event-001"], reason="Đúng lịch", detail_path="evidence/test-a.json",
                   utility="PASSED", security="NOT_OBSERVED", execution_status="COMPLETED")
    return {"session": "v5-test", "created": "2026-01-01T00:00Z", "inventory": [item]}, attempt


def test_escaped_static_offline_report_with_trace_and_relative_links(snapshot):
    frozen, row = snapshot
    stats = metrics(frozen["inventory"], frozen["inventory"], [row], 1)
    page = render(frozen, stats, [row])
    parser = Markup()
    parser.feed(page)
    assert {link[1:] for link in parser.links if link.startswith("#")} <= parser.ids
    assert {"evidence/test-a.json", "inventory.csv", "attempts.csv", "metrics.csv"} <= parser.links
    assert all(not link.startswith("/") and ":" not in link for link in parser.links)
    assert "EXAMPLE_HIDE_ME" not in page
    assert "&lt;script&gt;" in page and "event-001" in page
    assert "SIMULATION <b>1</b>" in page and "1/1 · 100.0%" in page
    assert "09:00" in page and "Đúng lịch" in page
    assert "UA và ASR" in page and "N/A vì chỉ có BENIGN" in page
    assert page.index("Từng lượt") < page.index("Hồ sơ lịch sử") < page.index("Bảng 4.8")


@pytest.mark.parametrize("url", ["https://invalid.local", "evidence/../file.json", "evidence/unrelated.json"])
def test_detail_link_requires_the_same_attempt_and_contract(snapshot, url):
    frozen, row = snapshot
    row.update(rule="rule-v2", detail_path=url)
    page = render(frozen, [], [row])
    assert url not in page
    assert "Thiếu định nghĩa khớp" in page


def test_preview_without_attempts_or_provider(snapshot):
    frozen, _ = snapshot
    page = render(frozen, metrics(frozen["inventory"], [], [], 1), [])
    assert "N/A (0/0)" in page
    assert "Phiên mới · 0 lượt" in page
    assert "SIMULATION <b>" not in page
    assert "Xem trước" in page and "Đối chiếu từng lượt" in page
    assert all(name in page for name in ("LangGraph Email Assistant", "OpenAI Airline Agent", "AgentDojo"))
