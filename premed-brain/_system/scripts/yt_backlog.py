#!/usr/bin/env python3
"""MODE 1 — BACKLOG: Process oldest-first videos from tracked channels."""

import argparse
import sys

from yt_utils import (
    get_video_metadata,
    download_transcript,
    is_seen,
    list_channel_videos,
    load_registry,
    mark_seen,
    save_transcript_md,
    update_backlog,
    video_url,
)

MAX_PER_RUN = 5


def run_backlog(channel_name: str | None = None, limit: int = MAX_PER_RUN):
    registry = load_registry()
    channels = registry["youtube"]["tier1"]

    if channel_name:
        channels = [c for c in channels if c["name"].lower() == channel_name.lower()]
        if not channels:
            print(f"Channel '{channel_name}' not found in registry.", file=sys.stderr)
            print("Available:", ", ".join(c["name"] for c in registry["youtube"]["tier1"]))
            sys.exit(1)

    total_processed = 0

    for ch in channels:
        print(f"\n{'='*60}")
        print(f"BACKLOG: {ch['name']}")
        print(f"{'='*60}")

        # List all videos from channel
        print(f"  Fetching video list for {ch['name']}...")
        videos = list_channel_videos(ch["channel_id"])
        if not videos:
            print(f"  No videos found, skipping.")
            continue

        print(f"  Found {len(videos)} total videos.")

        # Reverse so oldest is first
        videos.reverse()

        # Filter to unseen only
        unseen = [v for v in videos if not is_seen(video_url(v["id"]))]
        print(f"  {len(unseen)} unseen videos remaining.")

        if not unseen:
            print(f"  Channel fully processed!")
            update_backlog(ch["name"], "youtube", len(videos), 0)
            continue

        # Process up to limit
        batch = unseen[:limit]
        processed = 0

        for i, v in enumerate(batch, 1):
            url = video_url(v["id"])
            print(f"\n  [{i}/{len(batch)}] {v['title']}")
            print(f"    URL: {url}")

            # Double-check dedup before download
            if is_seen(url):
                print(f"    Already seen, skipping.")
                continue

            # Get metadata
            meta = get_video_metadata(v["id"])
            print(f"    Date: {meta['upload_date']} | Duration: {meta['duration']}s")

            # Download transcript
            print(f"    Downloading transcript...")
            transcript = download_transcript(v["id"])
            if not transcript:
                print(f"    No transcript available, marking as seen (no-subs).")
                mark_seen(url, "youtube", v["title"], ch["name"], status="no-subs")
                processed += 1
                continue

            # Save to vault
            filepath = save_transcript_md(
                folder=ch["folder"],
                title=v["title"],
                channel=ch["name"],
                video_id=v["id"],
                transcript=transcript,
                mode="backlog",
                upload_date=meta["upload_date"],
                tags=ch.get("tags", []),
            )
            print(f"    Saved: {filepath}")

            # Mark in dedup db
            mark_seen(url, "youtube", v["title"], ch["name"], status="raw")
            processed += 1

        update_backlog(ch["name"], "youtube", len(videos), processed)
        total_processed += processed
        print(f"\n  Processed {processed} videos for {ch['name']}.")

    print(f"\n{'='*60}")
    print(f"BACKLOG COMPLETE: {total_processed} videos processed.")
    print(f"{'='*60}")
    return total_processed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Backlog mode: process oldest-first channel videos")
    parser.add_argument("--channel", type=str, help="Process specific channel (by name)")
    parser.add_argument("--limit", type=int, default=MAX_PER_RUN, help=f"Max videos per channel (default: {MAX_PER_RUN})")
    args = parser.parse_args()
    run_backlog(channel_name=args.channel, limit=args.limit)
