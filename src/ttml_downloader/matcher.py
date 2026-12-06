"""Metadata matching and scoring."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from .metadata import TrackInfo, normalize
from .providers.base import Candidate


@dataclass
class MatchDecision:
    candidate: Optional[Candidate] = None
    score: int = 0
    ambiguous: bool = False
    reason: str = ""


def _token_overlap(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    sa, sb = set(a.split()), set(b.split())
    if not sa or not sb:
        return 0.0
    inter = len(sa & sb)
    union = len(sa | sb)
    return inter / union if union else 0.0


def score_candidate(track: TrackInfo, cand: Candidate) -> int:
    score = 0
    t_track = normalize(track.title)
    t_cand = normalize(cand.track_name)
    a_track = normalize(track.artist)
    a_cand = normalize(cand.artist_name)
    al_track = normalize(track.album)
    al_cand = normalize(cand.album_name)
    isrc_track = (track.isrc or "").strip().upper()
    isrc_cand = (cand.isrc or "").strip().upper()

    # ISRC is the strongest identity a recording can have. A different ISRC
    # means a different recording (a remix, live version, etc.).
    if isrc_track and isrc_cand:
        if isrc_track != isrc_cand:
            return 0
        score += 60

    # Title (max 50)
    if t_track and t_cand:
        if t_track == t_cand:
            score += 50
        elif t_track in t_cand or t_cand in t_track:
            score += 35
        else:
            ov = _token_overlap(t_track, t_cand)
            score += int(ov * 30)
    else:
        # missing title info penalizes heavily
        score -= 10

    # Artist (max 30)
    if a_track and a_cand:
        if a_track == a_cand:
            score += 30
        elif a_track in a_cand or a_cand in a_track:
            score += 20
        else:
            # handle variations: token overlap
            ov = _token_overlap(a_track, a_cand)
            if ov >= 0.5:
                score += int(ov * 20)
    else:
        if not a_track:
            score -= 5  # unknown artist

    # Album (max 15)
    if al_track and al_cand:
        if al_track == al_cand:
            score += 15
        elif al_track in al_cand or al_cand in al_track:
            score += 10
        else:
            ov = _token_overlap(al_track, al_cand)
            if ov >= 0.5:
                score += int(ov * 10)

    # Duration (max 10) tolerance 3s or 4% up to 10s
    if track.duration > 0 and cand.duration > 0:
        diff = abs(track.duration - cand.duration)
        tol = max(3.0, min(10.0, track.duration * 0.04))
        if diff <= tol:
            score += 10
        elif diff <= tol * 2:
            score += 4
        else:
            score -= 5

    # Timing quality bonus
    if cand.worded():
        score += 3

    return max(0, min(100, score))


def choose_best(
    track: TrackInfo, candidates: List[Candidate], min_score: int = 70, delta: int = 5
) -> MatchDecision:
    if not candidates:
        return MatchDecision(reason="no_candidates")
    scored = sorted(
        ((score_candidate(track, c), c) for c in candidates),
        key=lambda x: x[0],
        reverse=True,
    )
    best_score, best_cand = scored[0]
    if best_score < min_score:
        return MatchDecision(score=best_score, reason="low_score")

    # Ambiguity check
    if len(scored) > 1:
        second_score, _ = scored[1]
        if best_score - second_score < delta and second_score >= min_score - 5:
            return MatchDecision(score=best_score, ambiguous=True, reason="ambiguous")

    # Title must match reasonably
    if normalize(track.title) and normalize(best_cand.track_name):
        t1 = normalize(track.title)
        t2 = normalize(best_cand.track_name)
        if t1 != t2 and t1 not in t2 and t2 not in t1 and _token_overlap(t1, t2) < 0.6:
            return MatchDecision(score=best_score, reason="bad_title")

    # Artist must match reasonably, allowing collaborations ("A, B" vs "A").
    if normalize(track.artist) and normalize(best_cand.artist_name):
        a1 = normalize(track.artist)
        a2 = normalize(best_cand.artist_name)
        if a1 != a2 and a1 not in a2 and a2 not in a1 and _token_overlap(a1, a2) < 0.4:
            return MatchDecision(score=best_score, reason="bad_artist")

    return MatchDecision(candidate=best_cand, score=best_score, reason="match")
