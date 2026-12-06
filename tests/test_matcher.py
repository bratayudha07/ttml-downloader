from pathlib import Path

from ttml_downloader.matcher import choose_best, score_candidate
from ttml_downloader.metadata import TrackInfo
from ttml_downloader.providers.base import Candidate


def test_score_high_exact():
    track = TrackInfo(path=Path("x.flac"), title="Idol", artist="YOASOBI", album="Idol", duration=210)
    cand = Candidate(source="AMLL", track_name="Idol", artist_name="YOASOBI", album_name="Idol", duration=213)
    s = score_candidate(track, cand)
    assert s >= 90


def test_choose_best_ambiguous():
    track = TrackInfo(path=Path("x.flac"), title="Idol", artist="YOASOBI", duration=210)
    c1 = Candidate(source="A", track_name="Idol", artist_name="YOASOBI", duration=213)
    c2 = Candidate(source="B", track_name="Idol", artist_name="YOASOBI", duration=214)
    dec = choose_best(track, [c1, c2])
    assert dec.ambiguous is True


def test_choose_best_title_mismatch():
    track = TrackInfo(path=Path("x.flac"), title="Zankyou Sanka", artist="Aimer", duration=240)
    cand = Candidate(source="A", track_name="Completely Different", artist_name="Aimer", duration=240)
    dec = choose_best(track, [cand])
    assert dec.candidate is None


def test_isrc_mismatch_rejected():
    track = TrackInfo(
        path=Path("x.flac"), title="Idol", artist="YOASOBI", duration=210, isrc="JPX123456789"
    )
    cand = Candidate(
        source="lrc.red",
        track_name="Idol",
        artist_name="YOASOBI",
        duration=210,
        isrc="JPX999999999",
        timing_type="word",
    )
    dec = choose_best(track, [cand])
    assert dec.candidate is None


def test_isrc_match_wins():
    track = TrackInfo(
        path=Path("x.flac"), title="Idol", artist="YOASOBI", duration=210, isrc="JPX123456789"
    )
    right = Candidate(
        source="lrc.red",
        track_name="Idol",
        artist_name="YOASOBI",
        duration=210,
        isrc="JPX123456789",
        timing_type="word",
    )
    other = Candidate(
        source="lrc.red",
        track_name="Idol",
        artist_name="YOASOBI",
        duration=190,
        isrc="JPX000000000",
        timing_type="word",
    )
    dec = choose_best(track, [other, right])
    assert dec.candidate is right

