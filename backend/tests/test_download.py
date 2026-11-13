import httpx
import pytest

from scoutiq import config
from scoutiq.ingest import download as dl


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    waits = []
    monkeypatch.setattr(dl, "_sleep", waits.append)
    return waits


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_download_then_skip(data_dir):
    calls = []

    def handler(request):
        calls.append(request.url.path)
        return httpx.Response(200, content=b"[1]")

    with _client(handler) as client:
        first = dl.download(["competitions.json"], client=client)
        second = dl.download(["competitions.json"], client=client)
        third = dl.download(["competitions.json"], client=client, refresh=True)
    assert (first.downloaded, first.skipped) == (["competitions.json"], [])
    assert (second.downloaded, second.skipped) == ([], ["competitions.json"])
    assert third.downloaded == ["competitions.json"]
    assert len(calls) == 2
    assert (config.RAW_DIR / "competitions.json").read_bytes() == b"[1]"
    assert not list(config.RAW_DIR.glob("*.part"))


def test_404_is_missing_and_not_retried(data_dir, no_sleep):
    calls = []

    def handler(request):
        calls.append(request.url.path)
        if request.url.path.endswith("events/2.json"):
            return httpx.Response(404)
        return httpx.Response(200, content=b"[]")

    with _client(handler) as client:
        report = dl.download(["events/1.json", "events/2.json"], client=client, workers=2)
    assert report.downloaded == ["events/1.json"]
    assert report.missing == ["events/2.json"]
    assert len(calls) == 2 and no_sleep == []
    assert not (config.RAW_DIR / "events" / "2.json").exists()


def test_retries_with_backoff_then_succeeds(data_dir, no_sleep):
    statuses = iter([503, 429])

    def handler(request):
        status = next(statuses, 200)
        if status == 200:
            return httpx.Response(200, content=b"ok")
        return httpx.Response(status)

    with _client(handler) as client:
        report = dl.download(["a.json"], client=client)
    assert report.downloaded == ["a.json"]
    assert no_sleep == [1, 2]


def test_gives_up_after_retries(data_dir, no_sleep):
    def handler(request):
        raise httpx.ConnectError("boom")

    with _client(handler) as client:
        report = dl.download(["a.json"], client=client)
    assert report.failed == ["a.json"] and report.downloaded == []
    assert no_sleep == [1, 2, 4, 8]
    assert not list(config.RAW_DIR.glob("*"))


def test_empty_file_is_downloaded_again(data_dir):
    target = config.RAW_DIR / "a.json"
    target.parent.mkdir(parents=True)
    target.write_bytes(b"")
    with _client(lambda request: httpx.Response(200, content=b"x")) as client:
        report = dl.download(["a.json"], client=client)
    assert report.downloaded == ["a.json"] and target.read_bytes() == b"x"
