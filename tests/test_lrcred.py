from pathlib import Path

from ttml_downloader.metadata import TrackInfo
from ttml_downloader.providers.lrcred import LrcRedProvider


class FakeResponse:
    def __init__(self, payload, status=200, content_type="application/json"):
        self.payload = payload
        self.status_code = status
        self.headers = {"Content-Type": content_type, "Retry-After": "0"}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"status {self.status_code}")

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, responses):
        self.headers = {}
        self.responses = list(responses)
        self.calls = []

    def get(self, url, params=None, timeout=None):
        self.calls.append(dict(params or {}))
        return self.responses.pop(0)


def item(track="Idol", artist="YOASOBI", timing="word", isrc="JPX123456789"):
    return {
        "track_name": track,
        "artist_name": artist,
        "album_name": "Idol",
        "duration": 210,
        "isrc": isrc,
        "timing_type": timing,
        "lyricsUrl": f"https://lrc.red/s/{isrc}.ttml",
    }


def test_isrc_is_queried_first():
    session = FakeSession([FakeResponse({"results": [item()]})])
    provider = LrcRedProvider(session=session)
    track = TrackInfo(
        path=Path("Idol.flac"),
        title="Idol",
        artist="YOASOBI",
        duration=210,
        isrc="JPX123456789",
    )

    result = provider.search(track)

    assert result.error is None
    assert len(result.candidates) == 1
    assert session.calls == [{"isrc": "JPX123456789"}]
    assert result.candidates[0].timing_type == "word"
    assert result.candidates[0].content_url.endswith(".ttml")


def test_album_is_retried_without_album():
    session = FakeSession(
        [
            FakeResponse({"results": []}),
            FakeResponse({"results": [item()]}),
        ]
    )
    provider = LrcRedProvider(session=session)
    track = TrackInfo(
        path=Path("Idol.flac"),
        title="Idol",
        artist="YOASOBI",
        album="Wrong Edition",
        duration=210,
    )

    result = provider.search(track)

    assert result.error is None
    assert len(result.candidates) == 1
    assert session.calls[0]["album"] == "Wrong Edition"
    assert "album" not in session.calls[1]
