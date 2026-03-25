#!/usr/bin/env python3
"""MODE 2 — FRONTIER: Find and process new/recent pre-med YouTube content."""

import argparse
import sys
from datetime import datetime, timedelta, timezone

from yt_utils import (
    download_transcript,
    get_video_metadata,
    is_seen,
    list_channel_videos,
    load_registry,
    mark_seen,
    save_transcript_md,
    search_youtube,
    video_url,
)

SEARCH_QUERIES = [
    "pre med admissions 2025 2026",
    "medical school application tips",
    "MCAT study tips",
]
MAX_SEARCH_RESULTS = 10
MAX_PER_RUN = 5


def check_tracked_channels_recent(days: int = 7) -> list[dict]:
    """Check tracked channels for videos from last N days."""
    registry = load_registry()
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
    recent = []

    for ch in registry["youtube"]["tier1"]:
        print(f"  Checking {ch['name']} for recent videos...")
        videos = list_channel_videos(ch["channel_id"])

        for v in videos[:20]:  # Only check recent portion of list
            url = video_url(v["id"])
            if is_seen(url):
                continue
            meta = get_video_metadata(v["id"])
            if meta["upload_date"] >= cutoff:
                recent.append({
                    **v,
                    "channel": ch["name"],
                    "folder": ch["folder"],
                    "tags": ch.get("tags", []),
                    "upload_date": meta["upload_date"],
                })

    return recent


def search_new_content() -> list[dict]:
    """Search YouTube for recent pre-med content."""
    found = []
    seen_ids = set()

    for query in SEARCH_QUERIES:
        print(f"  Searching: '{query}'...")
        results = search_youtube(query, max_results=MAX_SEARCH_RESULTS)

        for v in results:
            url = video_url(v["id"])
            if v["id"] in seen_ids or is_seen(url):
                continue
            seen_ids.add(v["id"])
            found.append({
                **v,
                "folder": "sources/youtube/_channels",
                "tags": [],
            })

    return found


def run_frontier(limit: int = MAX_PER_RUN):
    print(f"\n{'='*60}")
    print("FRONTIER: Scanning for new pre-med content")
    print(f"{'='*60}")

    # 1. Check tracked channels for recent uploads
    print("\n--- Checking tracked channels (last 7 days) ---")
    tracked_new = check_tracked_channels_recent(days=7)
    print(f"  Found {len(tracked_new)} new videos from tracked channels.")

    # 2. Search YouTube for recent content
    print("\n--- Searching YouTube ---")
    search_new = search_new_content()
    print(f"  Found {len(search_new)} new videos from search.")

    # Combine, tracked channels first (higher trust)
    all_new = tracked_new + search_new
    if not all_new:
        print("\nNo new content found.")
        return 0

    # Process up to limit
    batch = all_new[:limit]
    processed = 0

    for i, v in enumerate(batch, 1):
        url = video_url(v["id"])
        channel = v.get("channel", "unknown")
        print(f"\n  [{i}/{len(batch)}] {v['title']}")
        print(f"    Channel: {channel} | URL: {url}")

        # Double-check dedup
        if is_seen(url):
            print(f"    Already seen, skipping.")
            continue

        # Get metadata if not already present
        upload_date = v.get("upload_date")
        if not upload_date:
            meta = get_video_metadata(v["id"])
            upload_date = meta["upload_date"]
            print(f"    Date: {upload_date}")

        # Download transcript
        print(f"    Downloading transcript...")
        transcript = download_transcript(v["id"])
        if not transcript:
            print(f"    No transcript available, marking as no-subs.")
            mark_seen(url, "youtube", v["title"], channel, status="no-subs")
            processed += 1
            continue

        # Save to vault
        folder = v.get("folder", "sources/youtube/_channels")
        filepath = save_transcript_md(
            folder=folder,
            title=v["title"],
            channel=channel,
            video_id=v["id"],
            transcript=transcript,
            mode="frontier",
            upload_date=upload_date,
            tags=v.get("tags", []),
        )
        print(f"    Saved: {filepath}")

        mark_seen(url, "youtube", v["title"], channel, status="raw")
        processed += 1

    print(f"\n{'='*60}")
    print(f"FRONTIER COMPLETE: {processed} videos processed.")
    print(f"{'='*60}")
    return processed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Frontier mode: find new pre-med YouTube content")
    parser.add_argument("--limit", type=int, default=MAX_PER_RUN, help=f"Max videos to process (default: {MAX_PER_RUN})")
    args = parser.parse_args()
    run_frontier(limit=args.limit)
