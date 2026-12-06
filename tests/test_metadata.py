import tempfile, wave, array
from pathlib import Path

from ttml_downloader.metadata import read_metadata, normalize
from ttml_downloader.scanner import scan_music


def test_normalize():
    assert normalize("Hello, World!!") == "hello world"


def test_read_metadata_fallback_and_duration():
    d = Path(tempfile.mkdtemp())
    p = d / "Artist - Song.flac"  # flac not actually flac; use wav instead
    wav = d / "Artist - Song.wav"
    with wave.open(str(wav), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(array.array("h", [0] * 8000).tobytes())
    track = read_metadata(wav)
    assert track.title == "Artist - Song"  # filename fallback
    assert track.duration > 0.9


def test_scanner_finds_wav():
    d = Path(tempfile.mkdtemp())
    wav = d / "a.wav"
    wav.write_bytes(b"")
    files = scan_music(d)
    assert wav in files
