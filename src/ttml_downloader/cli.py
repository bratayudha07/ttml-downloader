"""CLI entry point."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Dict, List

from . import __version__
from .downloader import fetch_text, save_text
from .matcher import choose_best
from .metadata import read_metadata
from .scanner import scan_music
from .validator import is_valid_ttml
from .providers import LrcRedProvider
from .providers.base import ProviderResult
from .useragent import user_agent

PROVIDER_NAMES = {"lrcred"}

NAME_MAP = {
    "lrcred": "lrc.red",
}


def make_provider(name: str):
    if name == "lrcred":
        return LrcRedProvider()
    raise ValueError(f"Unknown provider: {name}")


def parse_providers(spec: str) -> List[str]:
    parts = [p.strip().lower() for p in spec.split(",") if p.strip()]
    for p in parts:
        if p not in PROVIDER_NAMES:
            raise ValueError(f"Unknown provider '{p}'. Use: {sorted(PROVIDER_NAMES)}")
    out: List[str] = []
    for p in parts:
        if p not in out:
            out.append(p)
    if not out:
        raise ValueError("No providers specified")
    return out


def existing_ttml(track_path: Path) -> Path:
    return track_path.with_suffix(".ttml")


def process_track(idx_total, track_path, provider_names, cfg) -> Dict:
    track = read_metadata(track_path)
    ttml_path = existing_ttml(track_path)
    result = {
        "index": idx_total,
        "track": track,
        "provider_lines": [],
        "outcome": "",
        "detail": "",
        "downloaded": False,
        "already": False,
        "not_found": False,
        "no_word": False,
        "ambiguous": False,
        "error": False,
        "provider_used": "",
    }

    if ttml_path.exists() and not cfg["force"]:
        result["already"] = True
        result["outcome"] = "already"
        result["detail"] = f"TTML already exists: {ttml_path.name}"
        return result

    provider_name = provider_names[0]
    provider = make_provider(provider_name)
    label = NAME_MAP[provider_name]

    try:
        pr: ProviderResult = provider.search(
            track, timeout=cfg["timeout"], retries=cfg["retries"]
        )
    except Exception as exc:  # noqa: BLE001
        result["error"] = True
        result["outcome"] = "error"
        result["detail"] = f"Provider error: {exc}"
        return result

    if pr.error:
        result["error"] = True
        result["outcome"] = "error"
        result["detail"] = f"Provider error: {pr.error}"
        return result

    # Word-only: never write a line-synced sidecar over lyrics the music file
    # already carries.
    word_candidates = [c for c in pr.candidates if c.worded()]
    if not word_candidates:
        result["no_word"] = True
        result["outcome"] = "no_word"
        if pr.candidates:
            result["detail"] = "Only line-level lyrics available; skipped"
        else:
            result["detail"] = "No word-level lyrics found"
        return result

    decision = choose_best(
        track,
        word_candidates,
        min_score=cfg["min_score"],
        delta=cfg["min_gap"],
    )
    if decision.ambiguous:
        result["ambiguous"] = True
        result["outcome"] = "ambiguous"
        result["detail"] = "Ambiguous word-level result"
        return result
    if not decision.candidate:
        result["not_found"] = True
        result["outcome"] = "not_found"
        if decision.reason == "low_score":
            result["detail"] = f"Low match (score {decision.score})"
        else:
            result["detail"] = "No confident match"
        return result

    candidate = decision.candidate
    try:
        text = fetch_text(
            candidate.content_url,
            timeout=cfg["timeout"],
            retries=cfg["retries"],
            ua=user_agent(),
        )
    except Exception as exc:  # noqa: BLE001
        result["error"] = True
        result["outcome"] = "error"
        result["detail"] = f"Fetch error: {exc}"
        return result

    if not is_valid_ttml(text, require_word=True):
        result["error"] = True
        result["outcome"] = "error"
        result["detail"] = "Downloaded file is not word-level TTML"
        return result

    result["provider_lines"].append((label, f"Word-level match (score {decision.score})"))
    result["provider_used"] = label

    if cfg["dry_run"]:
        result["outcome"] = "dry_run"
        result["detail"] = f"[dry-run] would save {ttml_path.name} ({label})"
        return result

    try:
        save_text(ttml_path, text)
    except Exception as exc:  # noqa: BLE001
        result["error"] = True
        result["outcome"] = "error"
        result["detail"] = f"Write error: {exc}"
        return result

    result["downloaded"] = True
    result["outcome"] = "downloaded"
    result["detail"] = f"Downloaded: {ttml_path.name} ({label})"
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Download word-level TTML lyrics from lrc.red for a local music library"
    )
    parser.add_argument("music_dir", help="Root music directory")
    parser.add_argument("--dry-run", action="store_true", help="Simulate without downloading")
    parser.add_argument("--force", action="store_true", help="Overwrite existing .ttml files")
    parser.add_argument(
        "--provider",
        default="lrcred",
        help="Provider, comma separated (default: lrcred)",
    )
    parser.add_argument("--workers", type=int, default=2, help="Parallel workers (default: 2)")
    parser.add_argument("--min-score", type=int, default=70, help="Minimum match score")
    parser.add_argument("--min-gap", type=int, default=5, help="Ambiguity score gap")
    parser.add_argument("--timeout", type=int, default=20, help="HTTP timeout seconds")
    parser.add_argument("--retries", type=int, default=3, help="HTTP retries")
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    args = parser.parse_args(argv)

    music_dir = Path(args.music_dir).expanduser()
    provider_names = parse_providers(args.provider)

    cfg = {
        "dry_run": args.dry_run,
        "force": args.force,
        "min_score": args.min_score,
        "min_gap": args.min_gap,
        "timeout": args.timeout,
        "retries": args.retries,
    }

    tracks = scan_music(music_dir)
    total = len(tracks)

    print("TTML Lyrics Downloader (lrc.red, word-level)\n")
    print(f"Scanning music directory: {music_dir}")
    print(f"Found: {total} tracks\n")

    stats = {
        "total": total,
        "already": 0,
        "downloaded": 0,
        "not_found": 0,
        "no_word": 0,
        "ambiguous": 0,
        "errors": 0,
        "dry_run": 0,
    }

    indexed = list(enumerate(tracks, start=1))

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as executor:
        future_map = {
            executor.submit(
                process_track, i, path, provider_names, cfg
            ): (i, path)
            for i, path in indexed
        }
        for future in as_completed(future_map):
            i, path = future_map[future]
            try:
                res = future.result()
            except Exception as exc:  # noqa: BLE001
                print(f"[{i}/{total}] {path.name}")
                print(f"      Unexpected error: {exc}")
                stats["errors"] += 1
                continue

            track = res["track"]
            print(f"[{i}/{total}] {track.title}")
            for pname, line in res["provider_lines"]:
                print(f"      {pname}: {line}")
            if res["detail"]:
                print(f"      {res['detail']}")
            print()

            if res["already"]:
                stats["already"] += 1
            elif res["downloaded"]:
                stats["downloaded"] += 1
            elif res["outcome"] == "dry_run":
                stats["dry_run"] += 1
            elif res["no_word"]:
                stats["no_word"] += 1
            elif res["ambiguous"]:
                stats["ambiguous"] += 1
            elif res["not_found"]:
                stats["not_found"] += 1
            else:
                stats["errors"] += 1

    print("-" * 32)
    print(f"Total tracks       : {stats['total']}")
    print(f"Already available  : {stats['already']}")
    print(f"Downloaded         : {stats['downloaded']}")
    if stats["dry_run"]:
        print(f"Dry-run matches    : {stats['dry_run']}")
    print(f"No word-level      : {stats['no_word']}")
    print(f"Not found          : {stats['not_found']}")
    print(f"Ambiguous          : {stats['ambiguous']}")
    print(f"Errors             : {stats['errors']}")
    print("-" * 32)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
