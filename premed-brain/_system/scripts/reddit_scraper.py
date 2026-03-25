#!/usr/bin/env python3
"""Reddit scraper for pre-med subreddits using .json endpoints (no API key)."""

import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

# Reuse shared vault constants and dedup functions
sys.path.insert(0, str(Path(__file__).resolve().parent))
from yt_utils import VAULT_ROOT, DEDUP_DB, get_db, is_seen, mark_seen, slugify, load_registry

HEADERS = {"User-Agent": "PreMedBrain/1.0 (research project)"}
REQUEST_DELAY = 2  # seconds between all requests
RATE_LIMIT_BACKOFF = 30  # seconds to wait on 429
MAX_COMMENTS = 10
MAX_POSTS_PER_SUB = 25

# Flairs that trigger special handling
ACCEPTED_FLAIRS = {"accepted", "committed"}
CYCLE_FLAIRS = {"cycle", "sankey", "results", "recap"}
HIGH_PRIORITY_FLAIRS = {"school list", "wamc", "what are my chances"}
HIGH_ENGAGEMENT_THRESHOLD = 100

# Patterns for extracting stats from post text
# Enhanced GPA patterns to catch more formats
GPA_PATTERN = re.compile(
    r"(?:(?:c?gpa|cumulative|overall)\s*[:\-]?\s*(\d\.\d{1,2})|(\d\.\d{1,2})\s*(?:c?gpa|cumulative))", re.IGNORECASE
)
SGPA_PATTERN = re.compile(
    r"(?:(?:s?gpa|science)\s*[:\-]?\s*(\d\.\d{1,2})|(\d\.\d{1,2})\s*(?:s?gpa|science))", re.IGNORECASE
)
# Postbacc GPA
POSTBACC_PATTERN = re.compile(
    r"(?:(?:post\s*ba?cc?|diy)\s*[:\-]?\s*(\d\.\d{1,2}))", re.IGNORECASE
)
# Final or updated GPA (e.g., "got my GPA up to 3.18")
FINAL_GPA_PATTERN = re.compile(
    r"(?:(?:up to|final|ended with)\s*(\d\.\d{1,2}))", re.IGNORECASE
)
# MCAT patterns - enhanced
MCAT_PATTERN = re.compile(
    r"(?:(?:mcat)\s*[:\-]?\s*(\d{3})|(\d{3})\s*(?:mcat))", re.IGNORECASE
)
# MCAT section breakdown (e.g., "128/128/131/127")
MCAT_BREAKDOWN_PATTERN = re.compile(
    r"\b(12[0-9]|13[0-2])/(12[0-9]|13[0-2])/(12[0-9]|13[0-2])/(12[0-9]|13[0-2])\b"
)
# Matches "3.8/519" shorthand common on Reddit
SLASH_STATS_PATTERN = re.compile(r"\b(\d\.\d{1,2})\s*/\s*(\d{3})\b")
# School patterns
SCHOOL_PATTERN = re.compile(
    r"\b(?:accepted?\s+(?:to|at)|committed?\s+to|attending|going to|matriculating at)\s+([A-Z][A-Za-z\s&']+?)(?:\.|,|!|\n|$)",
    re.IGNORECASE,
)
# URM/ORM status
URM_PATTERN = re.compile(r"\b(URM|ORM|underrepresented)\b", re.IGNORECASE)
# State residency
STATE_PATTERN = re.compile(r"\b(?:state|resident|residency)\s*[:\-]?\s*([A-Z]{2})\b", re.IGNORECASE)
# Clinical hours
CLINICAL_HOURS_PATTERN = re.compile(r"(\d+)\s*(?:hours?|hrs?)\s*(?:of\s*)?(?:clinical|patient\s*care)", re.IGNORECASE)
# Research hours/publications
RESEARCH_HOURS_PATTERN = re.compile(r"(\d+)\s*(?:hours?|hrs?)\s*(?:of\s*)?research", re.IGNORECASE)
PUBLICATIONS_PATTERN = re.compile(r"(\d+)\s*(?:pubs?|publications?|papers?)", re.IGNORECASE)
# Volunteering hours
VOLUNTEER_HOURS_PATTERN = re.compile(r"(\d+)\s*(?:hours?|hrs?)\s*(?:of\s*)?(?:volunteer|service)", re.IGNORECASE)


def reddit_get(url: str, params: dict | None = None) -> dict | None:
    """Fetch a Reddit .json endpoint with rate-limit retry."""
    for attempt in range(2):
        try:
            resp = requests.get(url, headers=HEADERS, params=params, timeout=30)
            if resp.status_code == 429:
                if attempt == 0:
                    print(f"    Rate limited (429). Backing off {RATE_LIMIT_BACKOFF}s...")
                    time.sleep(RATE_LIMIT_BACKOFF)
                    continue
                else:
                    print(f"    Rate limited again after backoff. Skipping.", file=sys.stderr)
                    return None
            if resp.status_code == 403:
                print(f"    Forbidden (403) for {url}. Subreddit may be private.", file=sys.stderr)
                return None
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            print(f"    Request error: {e}", file=sys.stderr)
            if attempt == 0:
                time.sleep(REQUEST_DELAY)
                continue
            return None
    return None


def extract_stats(text: str, title: str) -> dict:
    """Extract comprehensive applicant stats from post text + title."""
    combined = f"{title}\n{text}"
    stats = {}

    # Try "3.8/519" shorthand first (most common Reddit format)
    slash_match = SLASH_STATS_PATTERN.search(combined)
    if slash_match:
        stats["gpa"] = slash_match.group(1)
        stats["mcat"] = slash_match.group(2)
    else:
        # GPA - try multiple patterns
        gpa_match = GPA_PATTERN.search(combined)
        if gpa_match:
            stats["gpa"] = gpa_match.group(1) or gpa_match.group(2)

        # Science GPA
        sgpa_match = SGPA_PATTERN.search(combined)
        if sgpa_match:
            stats["sgpa"] = sgpa_match.group(1) or sgpa_match.group(2)

        # Postbacc GPA
        postbacc_match = POSTBACC_PATTERN.search(combined)
        if postbacc_match:
            stats["postbacc_gpa"] = postbacc_match.group(1)

        # Final GPA (if different from initial)
        final_gpa_match = FINAL_GPA_PATTERN.search(combined)
        if final_gpa_match and not stats.get("gpa"):
            stats["gpa"] = final_gpa_match.group(1)

        # MCAT
        mcat_match = MCAT_PATTERN.search(combined)
        if mcat_match:
            stats["mcat"] = mcat_match.group(1) or mcat_match.group(2)

    # MCAT section breakdown
    mcat_breakdown_match = MCAT_BREAKDOWN_PATTERN.search(combined)
    if mcat_breakdown_match:
        stats["mcat_breakdown"] = f"{mcat_breakdown_match.group(1)}/{mcat_breakdown_match.group(2)}/{mcat_breakdown_match.group(3)}/{mcat_breakdown_match.group(4)}"

    # School(s)
    school_matches = SCHOOL_PATTERN.findall(combined)
    if school_matches:
        if len(school_matches) == 1:
            stats["school"] = school_matches[0].strip()
        else:
            # Multiple acceptances - save as list
            stats["schools"] = [s.strip() for s in school_matches]

    # URM/ORM status
    urm_match = URM_PATTERN.search(combined)
    if urm_match:
        stats["urm_orm"] = urm_match.group(1).upper()

    # State residency
    state_match = STATE_PATTERN.search(combined)
    if state_match:
        stats["state"] = state_match.group(1).upper()

    # Clinical hours
    clinical_match = CLINICAL_HOURS_PATTERN.search(combined)
    if clinical_match:
        stats["clinical_hours"] = clinical_match.group(1)

    # Research hours
    research_match = RESEARCH_HOURS_PATTERN.search(combined)
    if research_match:
        stats["research_hours"] = research_match.group(1)

    # Publications
    pubs_match = PUBLICATIONS_PATTERN.search(combined)
    if pubs_match:
        stats["publications"] = pubs_match.group(1)

    # Volunteer hours
    volunteer_match = VOLUNTEER_HOURS_PATTERN.search(combined)
    if volunteer_match:
        stats["volunteer_hours"] = volunteer_match.group(1)

    return stats


def classify_post(flair: str, upvotes: int, title: str = "") -> tuple[list[str], bool]:
    """Return (extra_topics, is_high_priority) based on flair and engagement."""
    extra_topics = []
    high_priority = False
    flair_lower = (flair or "").lower()
    title_lower = (title or "").lower()

    # Acceptance posts
    if any(f in flair_lower for f in ACCEPTED_FLAIRS):
        extra_topics.append("acceptance")
        extra_topics.append("stats")

    # Cycle results / sankey posts (high value for empirical data)
    if any(f in flair_lower for f in CYCLE_FLAIRS) or any(f in title_lower for f in CYCLE_FLAIRS):
        extra_topics.append("cycle-results")
        extra_topics.append("stats")
        high_priority = True

    # School list / WAMC posts
    if any(f in flair_lower for f in HIGH_PRIORITY_FLAIRS):
        extra_topics.append("school-list")
        high_priority = True

    # High engagement threshold
    if upvotes >= HIGH_ENGAGEMENT_THRESHOLD:
        extra_topics.append("high-engagement")

    return extra_topics, high_priority


def fetch_top_comments(permalink: str) -> list[dict]:
    """Fetch top comments for a post via its permalink .json endpoint."""
    url = f"https://www.reddit.com{permalink}.json"
    time.sleep(REQUEST_DELAY)
    data = reddit_get(url)
    if not data or not isinstance(data, list) or len(data) < 2:
        return []

    comments_listing = data[1].get("data", {}).get("children", [])
    comments = []
    for child in comments_listing:
        if child.get("kind") != "t1":
            continue
        c = child.get("data", {})
        body = c.get("body", "").strip()
        if not body or body == "[deleted]" or body == "[removed]":
            continue
        comments.append({
            "author": c.get("author", "[deleted]"),
            "score": c.get("score", 0),
            "body": body,
        })

    # Sort by score descending, take top N
    comments.sort(key=lambda x: x["score"], reverse=True)
    return comments[:MAX_COMMENTS]


def format_post_markdown(post: dict, comments: list[dict]) -> str:
    """Build the full markdown file content with frontmatter."""
    title = post["title"]
    safe_title = title.replace('"', '\\"')
    subreddit = post["subreddit"]
    url = post["url"]
    author = post["author"]
    upvotes = post["upvotes"]
    flair = post.get("flair") or ""
    date_posted = post["date_posted"]
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    topics = json.dumps(post.get("topics", []))
    key_stats = post.get("key_stats", {})
    body = post.get("body", "")

    # Build frontmatter
    lines = [
        "---",
        f'title: "{safe_title}"',
        f'subreddit: "{subreddit}"',
        f'url: "{url}"',
        f'author: "{author}"',
        f"upvotes: {upvotes}",
        f'flair: "{flair}"',
        f"date_posted: {date_posted}",
        f"date_ingested: {now}",
        f"topics: {topics}",
    ]
    if key_stats:
        stats_str = json.dumps(key_stats)
        lines.append(f"key_stats: {stats_str}")
    else:
        lines.append("key_stats: {}")
    lines.append('status: "raw"')
    lines.append("---")
    lines.append("")
    lines.append(f"# {title}")
    lines.append("")

    if body:
        lines.append(body)
        lines.append("")

    # Top comments section
    if comments:
        lines.append("## Top Comments")
        lines.append("")
        for c in comments:
            lines.append(f"**u/{c['author']}** (score: {c['score']})")
            lines.append("")
            # Indent comment body as blockquote
            for comment_line in c["body"].split("\n"):
                lines.append(f"> {comment_line}")
            lines.append("")

    return "\n".join(lines)


def scrape_subreddit(sub_config: dict, time_filter: str = "week", limit: int = MAX_POSTS_PER_SUB):
    """Scrape top posts from a single subreddit."""
    name = sub_config["name"]
    folder = sub_config["folder"]
    base_tags = sub_config.get("tags", [])

    # Extract subreddit name from "r/premed" format
    sub_name = name.replace("r/", "")
    print(f"\n  Fetching top/{time_filter} from {name} (limit {limit})...")

    url = f"https://www.reddit.com/r/{sub_name}/top.json"
    params = {"t": time_filter, "limit": limit}
    time.sleep(REQUEST_DELAY)
    data = reddit_get(url, params)

    if not data:
        print(f"  Failed to fetch {name}.")
        return 0

    posts = data.get("data", {}).get("children", [])
    print(f"  Got {len(posts)} posts.")

    dest_dir = VAULT_ROOT / folder
    dest_dir.mkdir(parents=True, exist_ok=True)

    processed = 0
    for post_wrapper in posts:
        if post_wrapper.get("kind") != "t3":
            continue
        p = post_wrapper.get("data", {})

        title = p.get("title", "Untitled")
        permalink = p.get("permalink", "")
        post_url = f"https://www.reddit.com{permalink}"
        author = p.get("author", "[deleted]")
        upvotes = p.get("ups", 0)
        flair = p.get("link_flair_text") or ""
        body = p.get("selftext", "")
        created_utc = p.get("created_utc", 0)
        date_posted = datetime.fromtimestamp(created_utc, tz=timezone.utc).strftime("%Y-%m-%d")

        # Dedup check BEFORE any further processing
        if is_seen(post_url):
            continue

        print(f"\n    [{processed + 1}] {title[:70]}...")
        print(f"      Flair: {flair or 'none'} | Upvotes: {upvotes} | Author: u/{author}")

        # Classify and extract
        extra_topics, is_high_priority = classify_post(flair, upvotes, title)
        topics = list(set(base_tags + extra_topics))

        key_stats = {}
        flair_lower = (flair or "").lower()
        title_lower = title.lower()
        # Extract stats from acceptance posts, cycle results, and sankey posts
        if (any(f in flair_lower for f in ACCEPTED_FLAIRS) or
            any(f in flair_lower for f in CYCLE_FLAIRS) or
            any(f in title_lower for f in CYCLE_FLAIRS)):
            key_stats = extract_stats(body, title)
            if key_stats:
                print(f"      Stats extracted: {key_stats}")

        if is_high_priority:
            print(f"      Tagged as HIGH PRIORITY")

        # Fetch top comments
        print(f"      Fetching comments...")
        comments = fetch_top_comments(permalink)
        print(f"      Got {len(comments)} comments.")

        # Also check comment text for stats if it's an accepted post
        if any(f in flair_lower for f in ACCEPTED_FLAIRS) and not key_stats:
            for c in comments[:3]:
                key_stats = extract_stats(c["body"], "")
                if key_stats:
                    print(f"      Stats from comments: {key_stats}")
                    break

        # Build post data
        post_data = {
            "title": title,
            "subreddit": name,
            "url": post_url,
            "author": author,
            "upvotes": upvotes,
            "flair": flair,
            "date_posted": date_posted,
            "topics": topics,
            "key_stats": key_stats,
            "body": body,
        }

        # Save markdown
        slug = slugify(title)
        filepath = dest_dir / f"{slug}.md"
        content = format_post_markdown(post_data, comments)
        with open(filepath, "w") as f:
            f.write(content)

        print(f"      Saved: {filepath.relative_to(VAULT_ROOT)}")

        # Mark in dedup db
        mark_seen(post_url, "reddit", title, name, status="raw")
        processed += 1

    return processed


def run_scraper(
    subreddit: str | None = None,
    time_filter: str = "week",
    limit: int = MAX_POSTS_PER_SUB,
):
    registry = load_registry()
    subs = registry["reddit"]["subreddits"]

    if subreddit:
        subs = [s for s in subs if s["name"].lower() == subreddit.lower()
                or s["name"].lower().replace("r/", "") == subreddit.lower().replace("r/", "")]
        if not subs:
            print(f"Subreddit '{subreddit}' not found in registry.", file=sys.stderr)
            available = ", ".join(s["name"] for s in registry["reddit"]["subreddits"])
            print(f"Available: {available}")
            sys.exit(1)

    total = 0
    print(f"{'='*60}")
    print(f"REDDIT SCRAPER: {time_filter} top posts")
    print(f"{'='*60}")

    for sub in subs:
        count = scrape_subreddit(sub, time_filter=time_filter, limit=limit)
        total += count
        print(f"\n  {sub['name']}: {count} new posts saved.")

    print(f"\n{'='*60}")
    print(f"SCRAPE COMPLETE: {total} total posts saved.")
    print(f"{'='*60}")
    return total


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Scrape pre-med subreddits for high-value posts")
    parser.add_argument("--subreddit", type=str, help="Scrape specific subreddit (e.g. r/premed)")
    parser.add_argument("--time", type=str, default="week", choices=["day", "week", "month", "year", "all"],
                        help="Time filter for top posts (default: week)")
    parser.add_argument("--limit", type=int, default=MAX_POSTS_PER_SUB, help=f"Max posts per sub (default: {MAX_POSTS_PER_SUB})")
    args = parser.parse_args()
    run_scraper(subreddit=args.subreddit, time_filter=args.time, limit=args.limit)
