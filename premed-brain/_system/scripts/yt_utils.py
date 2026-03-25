"""Shared utilities for yt-researcher: dedup, SRT parsing, markdown generation."""

import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

VAULT_ROOT = Path(__file__).resolve().parent.parent.parent
DEDUP_DB = VAULT_ROOT / "_system" / "dedup.db"
REGISTRY = VAULT_ROOT / "_system" / "source-registry.json"
VENV_BIN = Path.home() / "autoresearch-env" / "venv" / "bin"
YT_DLP = VENV_BIN / "yt-dlp"


def get_db():
    conn = sqlite3.connect(DEDUP_DB)
    conn.row_factory = sqlite3.Row
    return conn


def load_registry():
    with open(REGISTRY) as f:
        return json.load(f)


def is_seen(url: str) -> bool:
    with get_db() as conn:
        row = conn.execute("SELECT id FROM seen_sources WHERE url = ?", (url,)).fetchone()
        return row is not None


def mark_seen(url: str, source_type: str, title: str, channel: str, status: str = "raw"):
    now = datetime.now(timezone.utc).isoformat()
    content_hash = hashlib.sha256(url.encode()).hexdigest()
    with get_db() as conn:
        conn.execute(
            """INSERT OR IGNORE INTO seen_sources
               (url, content_hash, source_type, title, channel, first_seen_date, last_checked_date, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (url, content_hash, source_type, title, channel, now, now, status),
        )
        conn.commit()


def update_backlog(channel_name: str, platform: str, total: int, processed: int):
    now = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        existing = conn.execute(
            "SELECT id, processed_count FROM channel_backlog WHERE channel_name = ? AND platform = ?",
            (channel_name, platform),
        ).fetchone()
        if existing:
            conn.execute(
                """UPDATE channel_backlog
                   SET total_videos = ?, processed_count = processed_count + ?, last_backlog_scan = ?
                   WHERE id = ?""",
                (total, processed, now, existing["id"]),
            )
        else:
            conn.execute(
                """INSERT INTO channel_backlog (channel_name, platform, total_videos, processed_count, last_backlog_scan)
                   VALUES (?, ?, ?, ?, ?)""",
                (channel_name, platform, total, processed, now),
            )
        conn.commit()


def video_url(video_id: str) -> str:
    return f"https://www.youtube.com/watch?v={video_id}"


def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_]+", "-", text)
    text = re.sub(r"-+", "-", text)
    return text[:80].strip("-")


def list_channel_videos(channel_id: str) -> list[dict]:
    """List all videos from a channel. Returns list of {id, title}."""
    result = subprocess.run(
        [
            str(YT_DLP),
            "--flat-playlist",
            "--print", "id",
            "--print", "title",
            f"https://www.youtube.com/channel/{channel_id}/videos",
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode != 0:
        print(f"  yt-dlp list error: {result.stderr.strip()}", file=sys.stderr)
        return []

    lines = result.stdout.strip().split("\n")
    videos = []
    for i in range(0, len(lines) - 1, 2):
        vid_id = lines[i].strip()
        title = lines[i + 1].strip()
        if vid_id and title:
            videos.append({"id": vid_id, "title": title})
    return videos


def search_youtube(query: str, max_results: int = 10) -> list[dict]:
    """Search YouTube for videos matching query. Returns list of {id, title, channel}."""
    result = subprocess.run(
        [
            str(YT_DLP),
            "--flat-playlist",
            "--print", "id",
            "--print", "title",
            "--print", "channel",
            f"ytsearch{max_results}:{query}",
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode != 0:
        print(f"  yt-dlp search error: {result.stderr.strip()}", file=sys.stderr)
        return []

    lines = result.stdout.strip().split("\n")
    videos = []
    for i in range(0, len(lines) - 2, 3):
        vid_id = lines[i].strip()
        title = lines[i + 1].strip()
        channel = lines[i + 2].strip()
        if vid_id and title:
            videos.append({"id": vid_id, "title": title, "channel": channel})
    return videos


def download_transcript(video_id: str) -> str | None:
    """Download auto-generated English subtitles, return parsed plain text or None."""
    with tempfile.TemporaryDirectory() as tmpdir:
        out_template = os.path.join(tmpdir, "%(id)s")
        result = subprocess.run(
            [
                str(YT_DLP),
                "--write-auto-subs",
                "--sub-lang", "en",
                "--skip-download",
                "--convert-subs", "srt",
                "-o", out_template,
                video_url(video_id),
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if result.returncode != 0:
            print(f"  Subtitle download failed: {result.stderr.strip()}", file=sys.stderr)
            return None

        srt_path = os.path.join(tmpdir, f"{video_id}.en.srt")
        if not os.path.exists(srt_path):
            print(f"  No subtitles found for {video_id}", file=sys.stderr)
            return None

        with open(srt_path) as f:
            return parse_srt(f.read())


def parse_srt(srt_text: str) -> str:
    """Convert SRT subtitle text to clean plaintext."""
    lines = []
    prev_line = ""
    for line in srt_text.split("\n"):
        line = line.strip()
        # Skip sequence numbers, timestamps, and empty lines
        if not line or re.match(r"^\d+$", line) or re.match(r"\d{2}:\d{2}:\d{2}", line):
            continue
        # Remove HTML-style tags from auto-subs
        clean = re.sub(r"<[^>]+>", "", line)
        clean = clean.strip()
        # Deduplicate repeated lines (common in auto-subs)
        if clean and clean != prev_line:
            lines.append(clean)
            prev_line = clean
    return " ".join(lines)


def get_video_metadata(video_id: str) -> dict:
    """Fetch video metadata (upload date, description, etc.)."""
    result = subprocess.run(
        [
            str(YT_DLP),
            "--print", "%(upload_date)s",
            "--print", "%(channel)s",
            "--print", "%(duration)s",
            "--skip-download",
            video_url(video_id),
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if result.returncode != 0:
        return {"upload_date": "unknown", "channel": "unknown", "duration": "0"}

    lines = result.stdout.strip().split("\n")
    upload_date = lines[0].strip() if len(lines) > 0 else "unknown"
    channel = lines[1].strip() if len(lines) > 1 else "unknown"
    duration = lines[2].strip() if len(lines) > 2 else "0"

    # Format date from YYYYMMDD to YYYY-MM-DD
    if upload_date and len(upload_date) == 8 and upload_date != "unknown":
        upload_date = f"{upload_date[:4]}-{upload_date[4:6]}-{upload_date[6:8]}"

    return {"upload_date": upload_date, "channel": channel, "duration": duration}


def save_transcript_md(
    folder: str,
    title: str,
    channel: str,
    video_id: str,
    transcript: str,
    mode: str,
    upload_date: str = "unknown",
    tags: list[str] | None = None,
):
    """Save transcript as markdown with YAML frontmatter to the vault."""
    slug = slugify(title)
    dest_dir = VAULT_ROOT / folder
    dest_dir.mkdir(parents=True, exist_ok=True)
    filepath = dest_dir / f"{slug}.md"

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    tag_str = json.dumps(tags or [])
    url = video_url(video_id)

    safe_title = title.replace('"', '\\"')
    safe_channel = channel.replace('"', '\\"')

    frontmatter = f"""---
title: "{safe_title}"
channel: "{safe_channel}"
url: "{url}"
date_published: "{upload_date}"
date_ingested: "{now}"
mode: "{mode}"
topics: {tag_str}
summary: ""
status: "raw"
---"""

    content = f"{frontmatter}\n\n# {title}\n\n{transcript}\n"

    with open(filepath, "w") as f:
        f.write(content)

    return filepath
