#!/usr/bin/env python3
"""Helper utilities for the curiosity-engine skill. Handles file scanning,
queue management, and status updates. Claim extraction and scoring are done
by Claude — this script provides the plumbing."""

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from yt_utils import VAULT_ROOT, slugify

QUEUE_FILE = VAULT_ROOT / "_system" / "curiosity-queue.json"
CURIOSITY_DIR = VAULT_ROOT / "curiosity"
PROFILE_PATH = VAULT_ROOT / "me" / "profile.md"


def load_queue() -> dict:
    """Load the curiosity queue, creating if needed."""
    if QUEUE_FILE.exists():
        with open(QUEUE_FILE) as f:
            return json.load(f)
    return {"claims": [], "last_scan": None, "next_claim_id": 1}


def save_queue(queue: dict):
    """Save the curiosity queue to disk."""
    with open(QUEUE_FILE, "w") as f:
        json.dump(queue, f, indent=2)


def find_raw_sources() -> list[dict]:
    """Find all source files with status: raw in frontmatter.
    Returns list of {path, title, source_type, content}."""
    raw_files = []
    sources_dir = VAULT_ROOT / "sources"

    for md_file in sources_dir.rglob("*.md"):
        if md_file.name == "README.md":
            continue
        text = md_file.read_text(errors="replace")

        # Parse YAML frontmatter
        if not text.startswith("---"):
            continue
        end = text.find("---", 3)
        if end == -1:
            continue
        frontmatter = text[3:end]

        # Check for status: raw (or "raw")
        if not re.search(r'^status:\s*["\']?raw["\']?\s*$', frontmatter, re.MULTILINE):
            continue

        # Extract title
        title_match = re.search(r'^title:\s*["\']?(.+?)["\']?\s*$', frontmatter, re.MULTILINE)
        title = title_match.group(1) if title_match else md_file.stem

        # Determine source type from path
        rel = md_file.relative_to(sources_dir)
        parts = rel.parts
        source_type = parts[0] if parts else "unknown"  # youtube, reddit, articles, pdfs

        # Get content after frontmatter
        content = text[end + 3:].strip()

        raw_files.append({
            "path": str(md_file),
            "relative_path": str(md_file.relative_to(VAULT_ROOT)),
            "title": title,
            "source_type": source_type,
            "content": content,
            "content_preview": content[:3000],  # For Claude to analyze
        })

    return raw_files


def update_source_status(filepath: str, new_status: str = "analyzed"):
    """Update the status field in a source file's frontmatter."""
    path = Path(filepath)
    text = path.read_text(errors="replace")

    if not text.startswith("---"):
        return False
    end = text.find("---", 3)
    if end == -1:
        return False

    frontmatter = text[3:end]
    rest = text[end:]

    # Replace status field
    new_fm = re.sub(
        r'^(status:\s*)["\']?\w+["\']?\s*$',
        f'\\1"{new_status}"',
        frontmatter,
        flags=re.MULTILINE,
    )

    path.write_text(f"---{new_fm}{rest}")
    return True


def add_claim_to_queue(claim: dict) -> int:
    """Add a scored claim to the queue. Returns the claim ID."""
    queue = load_queue()
    claim_id = queue["next_claim_id"]

    claim_hash = hashlib.sha256(claim["text"].encode()).hexdigest()[:16]

    # Check for duplicate claims
    for existing in queue["claims"]:
        if existing.get("claim_hash") == claim_hash:
            return existing["id"]  # Already queued

    queue["claims"].append({
        "id": claim_id,
        "text": claim["text"],
        "claim_hash": claim_hash,
        "source_file": claim["source_file"],
        "source_title": claim.get("source_title", ""),
        "scores": {
            "surprise": claim.get("surprise", 0),
            "relevance": claim.get("relevance", 0),
            "verifiability": claim.get("verifiability", 0),
            "actionability": claim.get("actionability", 0),
        },
        "composite_score": claim.get("composite_score", 0),
        "status": "queued",
        "queued_date": datetime.now(timezone.utc).isoformat(),
        "spawned_searches": [],
        "resolution": None,
    })
    queue["next_claim_id"] = claim_id + 1
    save_queue(queue)
    return claim_id


def get_queued_claims(min_score: float = 7.0) -> list[dict]:
    """Get all queued claims above the minimum score threshold."""
    queue = load_queue()
    return [
        c for c in queue["claims"]
        if c["status"] == "queued" and c["composite_score"] >= min_score
    ]


def get_claim(claim_id: int) -> dict | None:
    """Get a specific claim by ID."""
    queue = load_queue()
    for c in queue["claims"]:
        if c["id"] == claim_id:
            return c
    return None


def update_claim_status(claim_id: int, status: str, resolution: str | None = None,
                        searches: list[str] | None = None):
    """Update a claim's status and optionally its resolution."""
    queue = load_queue()
    for c in queue["claims"]:
        if c["id"] == claim_id:
            c["status"] = status
            if resolution is not None:
                c["resolution"] = resolution
            if searches:
                c["spawned_searches"].extend(searches)
            c["resolved_date"] = datetime.now(timezone.utc).isoformat()
            break
    save_queue(queue)


def create_investigation_dir(claim_text: str) -> Path:
    """Create a curiosity/{claim-slug}/ directory for investigation output."""
    slug = slugify(claim_text)
    inv_dir = CURIOSITY_DIR / slug
    inv_dir.mkdir(parents=True, exist_ok=True)
    return inv_dir


def get_profile() -> str:
    """Read Sameer's profile for relevance scoring."""
    if PROFILE_PATH.exists():
        return PROFILE_PATH.read_text(errors="replace")
    return ""


def queue_summary() -> str:
    """Return a text summary of the current queue state."""
    queue = load_queue()
    claims = queue["claims"]
    total = len(claims)
    queued = sum(1 for c in claims if c["status"] == "queued")
    investigating = sum(1 for c in claims if c["status"] == "investigating")
    resolved = sum(1 for c in claims if c["status"] == "resolved")

    lines = [
        f"Curiosity Queue: {total} claims total",
        f"  Queued: {queued}",
        f"  Investigating: {investigating}",
        f"  Resolved: {resolved}",
    ]

    if queued > 0:
        top = sorted(
            [c for c in claims if c["status"] == "queued"],
            key=lambda x: x["composite_score"],
            reverse=True,
        )[:5]
        lines.append("\nTop queued claims:")
        for c in top:
            lines.append(f"  [{c['id']}] ({c['composite_score']:.1f}) {c['text'][:80]}")

    return "\n".join(lines)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Curiosity engine helpers")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("scan", help="Find all raw source files")
    sub.add_parser("status", help="Show queue summary")
    sub.add_parser("queued", help="List queued claims (score 7+)")
    mark_p = sub.add_parser("mark-analyzed", help="Mark source files as analyzed")
    mark_p.add_argument("files", nargs="+", help="File paths to mark")

    args = parser.parse_args()

    if args.command == "scan":
        raw = find_raw_sources()
        print(f"Found {len(raw)} raw source files:\n")
        for r in raw:
            preview_len = len(r["content"])
            print(f"  [{r['source_type']}] {r['title']}")
            print(f"    Path: {r['relative_path']}")
            print(f"    Content: {preview_len} chars")
            print()

    elif args.command == "status":
        print(queue_summary())

    elif args.command == "queued":
        claims = get_queued_claims()
        if not claims:
            print("No queued claims scoring 7+.")
        else:
            for c in sorted(claims, key=lambda x: x["composite_score"], reverse=True):
                print(f"[{c['id']}] Score: {c['composite_score']:.1f} | {c['text'][:80]}")
                print(f"     Source: {c['source_file']}")
                print()

    elif args.command == "mark-analyzed":
        for f in args.files:
            ok = update_source_status(f, "analyzed")
            print(f"  {'OK' if ok else 'FAIL'}: {f}")

    else:
        parser.print_help()
