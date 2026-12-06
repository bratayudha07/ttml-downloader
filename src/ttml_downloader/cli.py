"""CLI entry point."""

from __future__ import annotations

import argparse
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Dict, List

from .downloader import fetch_text, save_text
from .matcher import choose_best
from .metadata import TrackInfo, read_metadata
from .scanner import scan_music
from .validator import is_valid_ttml
from .providers import amll as amll_provider
from .providers import binimum as binimum_provider
from .providers.base import ProviderResult

PROVIDER_NAMES = {"amll", "binimum"}

NAME_MAP = {
    "amll": "AMLL",
    "binimum": "Binimum",
}


def make_provider(name: str, cache_dir: Path):
    if name == "amll":
        return amll_provider.AMLLProvider(cache_dir=cache_dir)
    if name == "binimum":
        return binimum_provider.BinimumProvider()
    raise ValueError(f"Unknown provider: {name}")


def parse_providers(spec: str) -> List[str]:
    parts = [p.strip().lower() for p in spec.split(",") if p.strip()]
    for p in parts:
        if p not in PROVIDER_NAMES:
            raise ValueError(f"Unknown provider '{p}'. Use: {sorted(PROVIDER_NAMES)}")
    # dedup preserve order
    out = []
    for p in parts:
        if p not in out:
            out.append(p)
    if not out:
        raise ValueError("No providers specified")
    return out


def existing_ttml(track_path: Path) -> Path:
    return track_path.with_suffix(".ttml")


def process_track(idx_total, track_path, provider_names, cache_dir, cfg) -> Dict:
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
        "ambiguous": False,
        "error": False,
        "provider_used": "",
    }

    if ttml_path.exists() and not cfg["force"]:
        result["already"] = True
        result["outcome"] = "already"
        result["detail"] = f"TTML already exists: {ttml_path.name}"
        return result

    providers = [make_provider(n, cache_dir) for n in provider_names]
    valid_candidates = []  # list of (provider_index, provider_name, candidate, score, decision)
    any_ambiguous = False
    any_error = False

    for pi, (pname, provider) in enumerate(zip(provider_names, providers)):
        try:
            pr: ProviderResult = provider.search(track, timeout=cfg["timeout"], retries=cfg["retries"])
        except Exception as exc:  # noqa: BLE001
            any_error = True
            result["provider_lines"].append((NAME_MAP[pname], f"Error: {exc}"))
            continue

        if pr.error:
            any_error = True
            result["provider_lines"].append((NAME_MAP[pname], f"Error: {pr.error}"))
            continue

        decision = choose_best(track, pr.candidates, min_score=cfg["min_score"], delta=cfg["min_gap"])
        if decision.ambiguous:
            any_ambiguous = True
            result["provider_lines"].append((NAME_MAP[pname], "Ambiguous result"))
            continue
        if not decision.candidate:
            label = "Not found"
            if decision.reason == "low_score":
                label = f"Low match (score {decision.score})"
            result["provider_lines"].append((NAME_MAP[pname], label))
            continue

        # fetch + validate
        try:
            text = fetch_text(decision.candidate.content_url, timeout=cfg["timeout"], retries=cfg["retries"])
        except Exception as exc:  # noqa: BLE001
            any_error = True
            result["provider_lines"].append((NAME_MAP[pname], f"Fetch error: {exc}"))
            continue
        if not is_valid_ttml(text):
            result["provider_lines"].append((NAME_MAP[pname], "Invalid TTML"))
            continue

        result["provider_lines"].append((NAME_MAP[pname], f"Match found (score {decision.score})"))
        valid_candidates.append((pi, pname, decision.candidate, decision.score))

    if valid_candidates:
        # choose best by timing (worded) then score then provider order
        best = max(valid_candidates, key=lambda x: (1 if x[2].worded() else 0, x[3], -x[0]))
        _, pname, cand, score = best
        result["provider_used"] = NAME_MAP[pname]
        if cfg["dry_run"]:
            result["outcome"] = "dry_run"
            result["detail"] = f"[dry-run] would save {ttml_path.name} ({NAME_MAP[pname]})"
            return result
        # download text again? already fetched; refetch to save? We can fetch once. Need store text.
        # To avoid refetch, fetch now with caching not implemented; fetch again cheap but extra. Instead refactor: store text in candidate extra.
        # We'll refetch final.
        try:
            final_text = fetch_text(cand.content_url, timeout=cfg["timeout"], retries=cfg["retries"])
        except Exception as exc:
            result["error"] = True
            result["outcome"] = "error"
            result["detail"] = f"Final fetch failed: {exc}"
            return result
        if not is_valid_ttml(final_text):
            result["error"] = True
            result["outcome"] = "error"
            result["detail"] = "Final TTML invalid"
            return result
        save_text(ttml_path, final_text)
        result["downloaded"] = True
        result["outcome"] = "downloaded"
        result["detail"] = f"Downloaded: {ttml_path.name} ({NAME_MAP[pname]})"
        return result

    if any_ambiguous:
        result["ambiguous"] = True
        result["outcome"] = "ambiguous"
        result["detail"] = "Ambiguous match"
        return result
    if any_error:
        result["error"] = True
        result["outcome"] = "error"
        result["detail"] = "Errors encountered"
        return result
    result["not_found"] = True
    result["outcome"] = "not_found"
    result["detail"] = "Not found"
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="TTML Lyrics Downloader (Apple Music via Binimum + AMLL)")
    parser.add_argument("music_dir", help="Root music directory")
    parser.add_argument("--dry-run", action="store_true", help="Simulate without downloading")
    parser.add_argument("--force", action="store_true", help="Overwrite existing .ttml files")
    parser.add_argument("--provider", default="amll,binimum", help="Provider order, comma separated: amll,binimum")
    parser.add_argument("--workers", type=int, default=4, help="Parallel workers")
    parser.add_argument("--min-score", type=int, default=70, help="Minimum match score")
    parser.add_argument("--min-gap", type=int, default=5, help="Ambiguity score gap")
    parser.add_argument("--timeout", type=int, default=20, help="HTTP timeout seconds")
    parser.add_argument("--retries", type=int, default=3, help="HTTP retries")
    parser.add_argument("--cache-dir", default=None, help="Cache directory (default ~/.cache/ttml-downloader)")
    args = parser.parse_args(argv)

    music_dir = Path(args.music_dir).expanduser()
    provider_names = parse_providers(args.provider)
    cache_dir = Path(args.cache_dir).expanduser() if args.cache_dir else Path.home() / ".cache" / "ttml-downloader"
    cache_dir.mkdir(parents=True, exist_ok=True)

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

    try:
        from rich.console import Console
        from rich.panel import Panel
        console = Console()
    except Exception:
        console = None

    print("TTML Lyrics Downloader\n")
    print(f"Scanning music directory: {music_dir}")
    print(f"Found: {total} tracks\n")

    stats = {
        "total": total,
        "already": 0,
        "downloaded": 0,
        "not_found": 0,
        "ambiguous": 0,
        "errors": 0,
        "dry_run": 0,
    }

    # map track index for progress
    indexed = list(enumerate(tracks, start=1))

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as executor:
        future_map = {
            executor.submit(process_track, i, path, provider_names, cache_dir, cfg): (i, path)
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
    print(f"Not found          : {stats['not_found']}")
    print(f"Ambiguous          : {stats['ambiguous']}")
    print(f"Errors             : {stats['errors']}")
    print("-" * 32)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
