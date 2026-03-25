#!/usr/bin/env python3
"""
Harvester Daemon — Continuously pulls content from YouTube, Reddit, and blogs,
filters through Ollama locally, and saves relevant results to the vault.

Usage:
    python harvester.py              # Run the daemon
    python harvester.py --once       # Run one full cycle then exit
    python harvester.py --status     # Print last cycle stats and exit
"""

import argparse
import json
import logging
import re
import signal
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

# ── Shared utilities ────────────────────────────────────────────────────────
sys.path.insert(0, str(Path(__file__).resolve().parent))
from yt_utils import (
    VAULT_ROOT,
    DEDUP_DB,
    get_db,
    is_seen,
    mark_seen,
    update_backlog,
    slugify,
    load_registry,
    list_channel_videos,
    search_youtube,
    download_transcript,
    get_video_metadata,
    save_transcript_md,
    video_url,
    YT_DLP,
)
from article_fetcher import (
    get_site_config,
    fetch_sitemap_urls,
    extract_links_from_blog_page,
    fetch_article,
    save_article_md,
)
from pdf_fetcher import (
    search_google_pdfs,
    download_pdf,
    extract_text_from_pdf,
    guess_title_from_text,
    save_pdf_md,
    scan_local_pdfs,
    PDF_DIR,
)

# ── Paths ───────────────────────────────────────────────────────────────────
STATE_FILE = VAULT_ROOT / "_system" / "harvester-state.json"
STATS_FILE = VAULT_ROOT / "_system" / "harvester-stats.json"
PROFILE_PATH = VAULT_ROOT / "me" / "profile.md"
PRIORITIES_FILE = VAULT_ROOT / "_system" / "research-priorities.json"

# ── Intervals (seconds) ────────────────────────────────────────────────────
YT_INTERVAL = 30 * 60       # 30 minutes
REDDIT_INTERVAL = 15 * 60   # 15 minutes
ARTICLE_INTERVAL = 2 * 3600 # 2 hours
PDF_INTERVAL = 24 * 3600    # 24 hours (PDFs are static, no need for frequent checks)

# ── Rate limits (seconds) ──────────────────────────────────────────────────
YT_DELAY = 3
REDDIT_DELAY = 2
ARTICLE_DELAY = 5

# ── Ollama ──────────────────────────────────────────────────────────────────
OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "llama3.1:8b"

# ── Search queries for YouTube frontier ─────────────────────────────────────
YT_FRONTIER_QUERIES = [
    "high stat medical school applicant strategy",
    "research heavy medical school applicant",
    "health equity medical school personal statement",
    "top 20 medical school tips 2026",
    "MCAT 520 study plan",
    "medical school secondary essay tips",
]

# ── Reddit title filters ───────────────────────────────────────────────────
# Use word-boundary patterns to avoid matching "do" in "How do I..."
REDDIT_TITLE_REJECT_EXACT = ["caribbean", "sub-500", "sub 500"]
# Only reject "DO" when it appears as a standalone word (osteopathic context)
REDDIT_TITLE_REJECT_PATTERNS = [
    r"\bDO\b",           # "DO" as standalone word (not "do" lowercase)
    r"\bD\.O\.\b",       # D.O. abbreviation
    r"\bosteopathic\b",  # explicit osteopathic
]
REDDIT_MIN_UPVOTES = 5  # Lowered — was 50, which filtered almost everything

# ── Logging ─────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(VAULT_ROOT / "_system" / "harvester.log"),
    ],
)
log = logging.getLogger("harvester")

# ── Graceful shutdown ───────────────────────────────────────────────────────
_shutdown = False


def _handle_signal(signum, frame):
    global _shutdown
    _shutdown = True
    log.info("Shutdown signal received. Finishing current task...")


signal.signal(signal.SIGINT, _handle_signal)
signal.signal(signal.SIGTERM, _handle_signal)

HEADERS = {"User-Agent": "PreMedBrain/1.0 (research project)"}


# ═══════════════════════════════════════════════════════════════════════════
# STATE MANAGEMENT
# ═══════════════════════════════════════════════════════════════════════════

def load_state() -> dict:
    """Load harvester state (last run times, query rotation index, etc.)."""
    if STATE_FILE.exists():
        with open(STATE_FILE) as f:
            return json.load(f)
    return {
        "last_yt_run": 0,
        "last_reddit_run": 0,
        "last_article_run": 0,
        "last_pdf_run": 0,
        "yt_frontier_query_idx": 0,
        "cycle_count": 0,
    }


def load_priorities() -> dict:
    """Load research priorities set by /voice-dump and /sync-context."""
    if not PRIORITIES_FILE.exists():
        return {"focus_topics": [], "focus_schools": [], "focus_queries": [],
                "boost_keywords": [], "topic_ttls": {}, "last_updated": ""}
    try:
        with open(PRIORITIES_FILE) as f:
            return json.load(f)
    except (json.JSONDecodeError, ValueError):
        return {"focus_topics": [], "focus_schools": [], "focus_queries": [],
                "boost_keywords": [], "topic_ttls": {}, "last_updated": ""}


def expire_priority_ttls(priorities: dict) -> bool:
    """Remove focus_topics whose TTL has expired (older than 3 days). Returns True if changed."""
    ttls = priorities.get("topic_ttls", {})
    if not ttls:
        return False

    now = datetime.now(timezone.utc).isoformat()[:10]
    expired = [topic for topic, expiry in ttls.items() if expiry <= now]
    if not expired:
        return False

    for topic in expired:
        ttls.pop(topic, None)
        if topic in priorities.get("focus_topics", []):
            priorities["focus_topics"].remove(topic)
        log.info("  Priority expired: %s", topic)

    priorities["topic_ttls"] = ttls
    with open(PRIORITIES_FILE, "w") as f:
        json.dump(priorities, f, indent=2)
    return True


def get_boosted_queries(priorities: dict) -> list[str]:
    """Build extra search queries from research priorities (2x frequency via duplication)."""
    queries = []
    for q in priorities.get("focus_queries", []):
        # Add each priority query twice for 2x frequency
        queries.append(q)
        queries.append(q)
    for school in priorities.get("focus_schools", []):
        queries.append(f"{school} medical school admissions")
    for topic in priorities.get("focus_topics", []):
        queries.append(f"{topic} pre-med")
    return queries


def save_state(state: dict):
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=2)


def append_stats(stats: dict):
    """Append a cycle stats entry to harvester-stats.json."""
    entries = []
    if STATS_FILE.exists():
        try:
            with open(STATS_FILE) as f:
                entries = json.load(f)
        except (json.JSONDecodeError, ValueError):
            entries = []
    entries.append(stats)
    # Keep last 500 entries
    if len(entries) > 500:
        entries = entries[-500:]
    with open(STATS_FILE, "w") as f:
        json.dump(entries, f, indent=2)


# ═══════════════════════════════════════════════════════════════════════════
# OLLAMA INTEGRATION
# ═══════════════════════════════════════════════════════════════════════════

FILTER_PROMPT_TEMPLATE = """You are a PERMISSIVE content filter for a pre-med research vault. Your job is to
ACCEPT almost everything and only reject content that is truly irrelevant. We are building
foundational knowledge 2 years before applying — cast a wide net.

The user is a pre-med student at Vanderbilt targeting MD programs with strong stats and research.

REJECT ONLY if the content is SPECIFICALLY AND EXCLUSIVELY about one of these:
- DO/osteopathic admissions (not just mentioning DO — must be exclusively DO-focused)
- Caribbean medical schools
- Sub-500 MCAT score recovery plans
- GPA repair / post-bacc programs as the sole topic
- Completely unrelated to medicine or pre-med life (e.g. cooking, sports scores, politics)

ACCEPT EVERYTHING ELSE, including but not limited to:
- Any general pre-med advice, even if basic or broad
- MCAT study tips at any score level (not just 515+)
- Application strategy, personal statements, secondaries, interviews
- Any medical school profiles, rankings, or admissions data
- Research opportunities, clinical experience, volunteering
- Health equity, public health, community health
- Student life, wellness, productivity, time management for pre-meds
- Gap year discussions, timeline planning
- Extracurricular advice, leadership, nonprofit work
- Diverse/non-traditional applicant experiences
- Content that mentions DO or PA in passing but is primarily about MD or general pre-med topics

When in doubt, ACCEPT. A relevance score of 3 or above means ACCEPT.
Only give scores of 1-2 to content that is genuinely useless for any pre-med student.

Respond in EXACTLY this JSON format (no other text):
{{
  "relevant": true or false,
  "relevance_score": 1-10,
  "summary": "3 sentence summary",
  "topics": ["tag1", "tag2", "tag3"],
  "key_claims": ["claim1", "claim2"]
}}

CONTENT TITLE: {title}
CONTENT SOURCE: {source}

CONTENT:
{content}"""


def ollama_filter(title: str, content: str, source: str) -> dict | None:
    """Send content to Ollama for relevance filtering. Returns parsed JSON or None."""
    # Truncate content to avoid overwhelming the model
    truncated = content[:6000] if len(content) > 6000 else content

    prompt = FILTER_PROMPT_TEMPLATE.format(
        title=title,
        source=source,
        content=truncated,
    )

    try:
        resp = requests.post(
            OLLAMA_URL,
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.1, "num_predict": 500},
            },
            timeout=120,
        )
        resp.raise_for_status()
        raw = resp.json().get("response", "")

        # Extract JSON from response (model sometimes wraps in markdown)
        json_start = raw.find("{")
        json_end = raw.rfind("}") + 1
        if json_start == -1 or json_end == 0:
            log.warning("Ollama response has no JSON: %s", raw[:200])
            return None

        result = json.loads(raw[json_start:json_end])
        return result

    except requests.ConnectionError:
        log.error("Cannot connect to Ollama at %s. Is it running?", OLLAMA_URL)
        return None
    except requests.Timeout:
        log.warning("Ollama request timed out for: %s", title[:60])
        return None
    except (json.JSONDecodeError, KeyError) as e:
        log.warning("Failed to parse Ollama response for '%s': %s", title[:60], e)
        return None
    except Exception as e:
        log.error("Ollama error: %s", e)
        return None


# ═══════════════════════════════════════════════════════════════════════════
# YOUTUBE SWEEP
# ═══════════════════════════════════════════════════════════════════════════

def yt_backlog(stats: dict):
    """Pick channel with lowest completion %, process next 10 unprocessed videos."""
    log.info("── YouTube Backlog ──")
    registry = load_registry()
    channels = registry["youtube"]["tier1"]

    # Find channel with lowest completion from dedup.db
    db = get_db()
    rows = db.execute(
        "SELECT channel_name, total_videos, processed_count FROM channel_backlog ORDER BY "
        "CAST(processed_count AS REAL) / MAX(total_videos, 1) ASC"
    ).fetchall()
    db.close()

    target_channel = None
    if rows:
        lowest_name = rows[0]["channel_name"]
        for ch in channels:
            if ch["name"].lower() == lowest_name.lower():
                target_channel = ch
                break

    if not target_channel:
        # Fall back to first channel
        target_channel = channels[0]

    log.info("  Target channel: %s", target_channel["name"])

    # List all videos
    all_videos = list_channel_videos(target_channel["channel_id"])
    if not all_videos:
        log.warning("  No videos found for %s", target_channel["name"])
        return

    # Filter to unseen
    unseen = [v for v in all_videos if not is_seen(video_url(v["id"]))]
    batch = unseen[:10]
    log.info("  %d total videos, %d unseen, processing %d", len(all_videos), len(unseen), len(batch))

    accepted = 0
    rejected = 0
    errors = 0

    for v in batch:
        if _shutdown:
            break
        vid_id = v["id"]
        title = v["title"]
        url = video_url(vid_id)

        log.info("  Processing: %s", title[:70])
        time.sleep(YT_DELAY)

        try:
            transcript = download_transcript(vid_id)
            if not transcript:
                log.info("    No transcript available, skipping")
                mark_seen(url, "youtube", title, target_channel["name"], status="no-subs")
                errors += 1
                continue

            # Ollama filter
            result = ollama_filter(title, transcript, f"YouTube / {target_channel['name']}")
            if not result:
                log.warning("    Ollama filter failed, skipping")
                errors += 1
                continue

            score = result.get("relevance_score", 0)
            if score < 3:
                log.info("    Filtered (score %d): %s", score, title[:50])
                mark_seen(url, "youtube", title, target_channel["name"], status="filtered")
                rejected += 1
                continue

            # Save to vault
            meta = get_video_metadata(vid_id)
            topics = result.get("topics", target_channel.get("tags", []))
            filepath = save_transcript_md(
                folder=target_channel["folder"],
                title=title,
                channel=target_channel["name"],
                video_id=vid_id,
                transcript=transcript,
                mode="backlog",
                upload_date=meta.get("upload_date", "unknown"),
                tags=topics,
            )

            # Update frontmatter with Ollama summary
            _patch_frontmatter(filepath, result.get("summary", ""))

            mark_seen(url, "youtube", title, target_channel["name"], status="raw")
            log.info("    Accepted (score %d): %s", score, filepath.name)
            accepted += 1

        except Exception as e:
            log.error("    Error processing %s: %s", vid_id, e)
            errors += 1

    # Update backlog tracking
    update_backlog(target_channel["name"], "youtube", len(all_videos), accepted)

    stats["yt_backlog_checked"] += len(batch)
    stats["yt_backlog_accepted"] += accepted
    stats["yt_backlog_rejected"] += rejected
    stats["yt_errors"] += errors


def yt_frontier(state: dict, stats: dict):
    """Search YouTube with rotating queries + boosted priority queries."""
    log.info("── YouTube Frontier ──")

    # Build combined query list: base queries + boosted priority queries
    priorities = load_priorities()
    boosted = get_boosted_queries(priorities)
    combined_queries = YT_FRONTIER_QUERIES + boosted
    if boosted:
        log.info("  Boosted queries from priorities: %s", boosted)

    if not combined_queries:
        combined_queries = YT_FRONTIER_QUERIES

    # Rotate through combined list
    idx = state.get("yt_frontier_query_idx", 0) % len(combined_queries)
    query = combined_queries[idx]
    state["yt_frontier_query_idx"] = (idx + 1) % len(combined_queries)

    log.info("  Search query: %s", query)
    results = search_youtube(query, max_results=10)
    log.info("  Found %d results", len(results))

    accepted = 0
    rejected = 0
    errors = 0

    for v in results:
        if _shutdown:
            break
        vid_id = v["id"]
        title = v["title"]
        channel = v.get("channel", "Unknown")
        url = video_url(vid_id)

        if is_seen(url):
            continue

        log.info("  Processing: %s", title[:70])
        time.sleep(YT_DELAY)

        try:
            transcript = download_transcript(vid_id)
            if not transcript:
                mark_seen(url, "youtube", title, channel, status="no-subs")
                errors += 1
                continue

            result = ollama_filter(title, transcript, f"YouTube / {channel}")
            if not result:
                errors += 1
                continue

            score = result.get("relevance_score", 0)
            if score < 3:
                log.info("    Filtered (score %d)", score)
                mark_seen(url, "youtube", title, channel, status="filtered")
                rejected += 1
                continue

            # Determine folder — use channel folder if known, else generic
            registry = load_registry()
            folder = None
            for ch in registry["youtube"]["tier1"]:
                if ch["name"].lower() == channel.lower():
                    folder = ch["folder"]
                    break
            if not folder:
                channel_slug = slugify(channel)
                folder = f"sources/youtube/_channels/{channel_slug}"

            meta = get_video_metadata(vid_id)
            topics = result.get("topics", [])
            filepath = save_transcript_md(
                folder=folder,
                title=title,
                channel=channel,
                video_id=vid_id,
                transcript=transcript,
                mode="frontier",
                upload_date=meta.get("upload_date", "unknown"),
                tags=topics,
            )
            _patch_frontmatter(filepath, result.get("summary", ""))
            mark_seen(url, "youtube", title, channel, status="raw")
            log.info("    Accepted (score %d): %s", score, filepath.name)
            accepted += 1

        except Exception as e:
            log.error("    Error: %s", e)
            errors += 1

    stats["yt_frontier_checked"] += len(results)
    stats["yt_frontier_accepted"] += accepted
    stats["yt_frontier_rejected"] += rejected
    stats["yt_errors"] += errors


def _patch_frontmatter(filepath: Path, summary: str):
    """Update the summary field in an existing markdown file's frontmatter."""
    if not summary or not filepath.exists():
        return
    text = filepath.read_text()
    safe_summary = summary.replace('"', '\\"').replace("\n", " ")
    text = text.replace('summary: ""', f'summary: "{safe_summary}"', 1)
    filepath.write_text(text)


# ═══════════════════════════════════════════════════════════════════════════
# REDDIT SWEEP
# ═══════════════════════════════════════════════════════════════════════════

def reddit_get_json(url: str, params: dict | None = None) -> dict | None:
    """Fetch a Reddit .json endpoint with retry."""
    for attempt in range(2):
        try:
            resp = requests.get(url, headers=HEADERS, params=params, timeout=30)
            if resp.status_code == 429:
                if attempt == 0:
                    log.warning("  Reddit rate limited, backing off 30s")
                    time.sleep(30)
                    continue
                return None
            if resp.status_code in (403, 404):
                return None
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            if attempt == 0:
                time.sleep(REDDIT_DELAY)
                continue
            log.warning("  Reddit request failed: %s", e)
            return None
    return None


def _process_reddit_posts(posts: list[dict], sub_name: str, folder: str,
                           base_tags: list[str], stats: dict, source_label: str):
    """Process a list of Reddit post wrappers — filter, fetch comments, save."""
    dest_dir = VAULT_ROOT / folder
    dest_dir.mkdir(parents=True, exist_ok=True)

    for post_wrapper in posts:
        if _shutdown:
            break
        if post_wrapper.get("kind") != "t3":
            continue

        p = post_wrapper.get("data", {})
        title = p.get("title", "")
        upvotes = p.get("ups", 0)
        permalink = p.get("permalink", "")
        post_url = f"https://www.reddit.com{permalink}"

        # Title filter
        title_lower = title.lower()
        if any(kw in title_lower for kw in REDDIT_TITLE_REJECT_EXACT):
            stats["reddit_rejected"] += 1
            continue
        if any(re.search(pat, title) for pat in REDDIT_TITLE_REJECT_PATTERNS):
            stats["reddit_rejected"] += 1
            continue

        # Upvote threshold (skip for search results and top/all — they're pre-qualified)
        if source_label in ("hot", "new") and upvotes < REDDIT_MIN_UPVOTES:
            continue

        # Dedup
        if is_seen(post_url):
            continue

        stats["reddit_checked"] += 1
        log.info("  Checking: %s (↑%d) [%s]", title[:60], upvotes, source_label)

        # Fetch full post + comments
        time.sleep(REDDIT_DELAY)
        post_data = reddit_get_json(f"https://www.reddit.com{permalink}.json")
        if not post_data or not isinstance(post_data, list):
            continue

        body = p.get("selftext", "")
        author = p.get("author", "[deleted]")
        flair = p.get("link_flair_text") or ""
        created_utc = p.get("created_utc", 0)
        date_posted = datetime.fromtimestamp(
            created_utc, tz=timezone.utc
        ).strftime("%Y-%m-%d")

        # Get top comments
        comments = []
        if len(post_data) >= 2:
            for child in post_data[1].get("data", {}).get("children", []):
                if child.get("kind") != "t1":
                    continue
                c = child.get("data", {})
                cbody = c.get("body", "").strip()
                if cbody and cbody not in ("[deleted]", "[removed]"):
                    comments.append({
                        "author": c.get("author", "[deleted]"),
                        "score": c.get("score", 0),
                        "body": cbody,
                    })
            comments.sort(key=lambda x: x["score"], reverse=True)
            comments = comments[:15]  # More comments for megathreads

        # Build content for Ollama
        ollama_content = f"{title}\n\n{body}"
        if comments:
            top_comments_text = "\n\n".join(
                f"Comment (score {c['score']}): {c['body'][:500]}"
                for c in comments[:5]
            )
            ollama_content += f"\n\nTop comments:\n{top_comments_text}"

        result = ollama_filter(title, ollama_content, f"Reddit / r/{sub_name}")
        if not result:
            stats["reddit_errors"] += 1
            continue

        score = result.get("relevance_score", 0)
        if not result.get("relevant", False) or score < 3:
            log.info("    Filtered (score %d)", score)
            mark_seen(post_url, "reddit", title, f"r/{sub_name}", status="filtered")
            stats["reddit_rejected"] += 1
            continue

        # Save
        topics = list(set(base_tags + result.get("topics", [])))
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        safe_title = title.replace('"', '\\"')
        safe_summary = result.get("summary", "").replace('"', '\\"').replace("\n", " ")

        md_lines = [
            "---",
            f'title: "{safe_title}"',
            f'subreddit: "r/{sub_name}"',
            f'url: "{post_url}"',
            f'author: "{author}"',
            f"upvotes: {upvotes}",
            f'flair: "{flair}"',
            f"date_posted: {date_posted}",
            f"date_ingested: {now}",
            f"topics: {json.dumps(topics)}",
            f'summary: "{safe_summary}"',
            f"relevance_score: {score}",
            f"key_stats: {{}}",
            f'status: "raw"',
            "---",
            "",
            f"# {title}",
            "",
        ]

        if body:
            md_lines.append(body)
            md_lines.append("")

        if comments:
            md_lines.append("## Top Comments")
            md_lines.append("")
            for c in comments:
                md_lines.append(f"**u/{c['author']}** (score: {c['score']})")
                md_lines.append("")
                for line in c["body"].split("\n"):
                    md_lines.append(f"> {line}")
                md_lines.append("")

        slug = slugify(title)
        filepath = dest_dir / f"{slug}.md"
        filepath.write_text("\n".join(md_lines))

        mark_seen(post_url, "reddit", title, f"r/{sub_name}", status="raw")
        log.info("    Accepted (score %d): %s", score, filepath.name)
        stats["reddit_accepted"] += 1


def reddit_sweep(stats: dict):
    """Fetch hot+new+top from subreddits, plus megathreads and search results."""
    log.info("── Reddit Sweep ──")
    registry = load_registry()
    subs = registry["reddit"]["subreddits"]

    # ── Standard sweep: hot + new + top for each subreddit ──
    for sub_config in subs:
        if _shutdown:
            break

        sub_name = sub_config["name"].replace("r/", "")
        folder = sub_config["folder"]
        base_tags = sub_config.get("tags", [])
        dest_dir = VAULT_ROOT / folder
        dest_dir.mkdir(parents=True, exist_ok=True)

        for sort in ("hot", "new", "top"):
            if _shutdown:
                break

            params = {"limit": 50}  # Increased from 25
            if sort == "top":
                params["t"] = "all"  # All time top posts

            log.info("  Fetching r/%s/%s", sub_name, sort)
            time.sleep(REDDIT_DELAY)
            url = f"https://www.reddit.com/r/{sub_name}/{sort}.json"
            data = reddit_get_json(url, params=params)
            if not data:
                log.warning("  Failed to fetch r/%s/%s", sub_name, sort)
                continue

            posts = data.get("data", {}).get("children", [])
            log.info("  Got %d posts from r/%s/%s", len(posts), sub_name, sort)

            _process_reddit_posts(posts, sub_name, folder, base_tags, stats, sort)

    # ── Megathread / search sweep ──
    megathreads = registry.get("reddit", {}).get("megathreads", [])
    for mt_config in megathreads:
        if _shutdown:
            break

        sub_name = mt_config["subreddit"]
        folder = mt_config["folder"]
        base_tags = mt_config.get("tags", [])
        search_queries = mt_config.get("search_queries", [])

        # Also load boosted queries from research priorities
        priorities = load_priorities()
        boosted = get_boosted_queries(priorities)
        all_queries = search_queries + boosted

        if not all_queries:
            continue

        log.info("  Reddit search sweep: r/%s (%d queries)", sub_name, len(all_queries))

        for query in all_queries:
            if _shutdown:
                break

            time.sleep(REDDIT_DELAY)
            search_url = f"https://www.reddit.com/r/{sub_name}/search.json"
            params = {
                "q": query,
                "restrict_sr": "on",
                "sort": "relevance",
                "t": "all",
                "limit": 10,
            }
            data = reddit_get_json(search_url, params=params)
            if not data:
                continue

            posts = data.get("data", {}).get("children", [])
            if posts:
                log.info("  Search '%s': %d results from r/%s", query[:40], len(posts), sub_name)
                _process_reddit_posts(posts, sub_name, folder, base_tags, stats, f"search:{query[:20]}")


# ═══════════════════════════════════════════════════════════════════════════
# ARTICLE SWEEP
# ═══════════════════════════════════════════════════════════════════════════

def article_sweep(stats: dict):
    """Check blog sources for new articles, filter with Ollama."""
    log.info("── Article Sweep ──")
    registry = load_registry()
    blogs = registry["articles"]["blogs"]

    for blog in blogs:
        if _shutdown:
            break

        blog_name = blog["name"]
        folder = blog["folder"]
        base_tags = blog.get("tags", [])

        log.info("  Checking: %s", blog_name)
        config = get_site_config(blog["url"])
        if not config:
            log.warning("  No site config for %s, skipping", blog["url"])
            continue

        # Get article URLs from blog listing page (frontier-style)
        links = extract_links_from_blog_page(blog["url"], config)

        # Also check sitemap for anything missed
        sitemap_url = config.get("sitemap_url")
        if sitemap_url:
            sitemap_entries = fetch_sitemap_urls(
                sitemap_url,
                blog_pattern=config.get("blog_url_pattern", "/blog/"),
                url_filter=config.get("url_filter"),
            )
            sitemap_links = [e["url"] for e in sitemap_entries]
            all_links = list(dict.fromkeys(links + sitemap_links))  # dedup preserving order
        else:
            all_links = links

        # Filter to unseen
        unseen = [url for url in all_links if not is_seen(url)]
        log.info("  %d total links, %d unseen", len(all_links), len(unseen))

        for url in unseen[:5]:  # max 5 per source per cycle
            if _shutdown:
                break

            stats["article_checked"] += 1
            log.info("  Fetching: %s", url[:80])
            time.sleep(ARTICLE_DELAY)

            try:
                article = fetch_article(url, config)
                if not article:
                    mark_seen(url, "article", url, blog_name, status="error")
                    stats["article_errors"] += 1
                    continue

                # Ollama filter
                result = ollama_filter(
                    article["title"],
                    article["body"][:6000],
                    f"Blog / {blog_name}",
                )
                if not result:
                    stats["article_errors"] += 1
                    continue

                score = result.get("relevance_score", 0)
                if not result.get("relevant", False) or score < 3:
                    log.info("    Filtered (score %d): %s", score, article["title"][:50])
                    mark_seen(url, "article", article["title"], blog_name, status="filtered")
                    stats["article_rejected"] += 1
                    continue

                # Override tags/summary with Ollama output
                topics = list(set(base_tags + result.get("topics", [])))
                article["summary"] = result.get("summary", article.get("summary", ""))

                filepath = save_article_md(
                    article=article,
                    source_name=blog_name,
                    folder=folder,
                    mode="harvester",
                    tags=topics,
                )
                mark_seen(url, "article", article["title"], blog_name, status="raw")
                log.info("    Accepted (score %d): %s", score, filepath.name)
                stats["article_accepted"] += 1

            except Exception as e:
                log.error("    Error fetching article: %s", e)
                stats["article_errors"] += 1


def pdf_sweep(stats: dict):
    """Search for PDFs, download, filter through Ollama, and save to vault.
    Also scans for local PDFs dropped into the vault."""
    log.info("── PDF Sweep ──")

    # ── Phase 1: Scan for local PDFs in the vault ──
    try:
        log.info("  Phase 1: Local PDF scan")
        local_count = scan_local_pdfs(limit=10)
        if local_count > 0:
            log.info("  Local PDFs ingested: %d", local_count)
            stats["pdf_accepted"] += local_count
    except Exception as e:
        log.error("  Local PDF scan failed: %s", e)
        stats["pdf_errors"] += 1

    if _shutdown:
        return

    # ── Phase 2: Search-based PDF ingestion with Ollama filtering ──
    log.info("  Phase 2: Search-based PDF ingestion")
    registry = load_registry()
    pdf_sources = registry.get("pdfs", {}).get("sources", [])

    if not pdf_sources:
        log.info("  No PDF sources configured in registry.")
        return

    # Build combined search queries: registry queries + boosted priority queries
    priorities = load_priorities()
    boosted = get_boosted_queries(priorities)
    boosted_pdf_queries = [f"{q} filetype:pdf" for q in boosted]
    if boosted_pdf_queries:
        log.info("  Boosted PDF queries from priorities: %d", len(boosted_pdf_queries))

    for source in pdf_sources:
        if _shutdown:
            break

        source_name = source["name"]
        folder = source.get("folder", "sources/pdfs")
        base_tags = source.get("tags", [])
        search_queries = source.get("search_queries", [])

        if not search_queries:
            continue

        # Mix in boosted queries for this source
        all_queries = search_queries + boosted_pdf_queries

        log.info("  Source: %s (%d queries)", source_name, len(all_queries))

        processed = 0

        for query in all_queries:
            if _shutdown or processed >= 5:
                break

            log.info("  Query: %s", query[:60])

            try:
                pdf_urls = search_google_pdfs(query, max_results=5)
            except Exception as e:
                log.error("  Search failed for '%s': %s", query[:40], e)
                stats["pdf_errors"] += 1
                continue

            if not pdf_urls:
                continue

            # Filter to unseen
            unseen = [url for url in pdf_urls if not is_seen(url)]
            if not unseen:
                continue

            for url in unseen[:3]:  # max 3 per query
                if _shutdown or processed >= 5:
                    break

                stats["pdf_checked"] += 1
                log.info("  Downloading: %s", url[:80])

                try:
                    pdf_bytes = download_pdf(url)
                    if not pdf_bytes:
                        mark_seen(url, "pdf", url, source_name, status="error")
                        stats["pdf_errors"] += 1
                        continue

                    # Extract text
                    text = extract_text_from_pdf(pdf_bytes)
                    if not text or len(text.strip()) < 100:
                        log.info("    Text too short (%d chars), skipping", len(text) if text else 0)
                        mark_seen(url, "pdf", url, source_name, status="error")
                        stats["pdf_errors"] += 1
                        continue

                    title = guess_title_from_text(text)

                    # ── Ollama filter (same as articles/reddit/youtube) ──
                    result = ollama_filter(
                        title,
                        text[:6000],
                        f"PDF / {source_name}",
                    )
                    if not result:
                        log.warning("    Ollama filter failed, skipping")
                        stats["pdf_errors"] += 1
                        continue

                    score = result.get("relevance_score", 0)
                    if not result.get("relevant", False) or score < 3:
                        log.info("    Filtered (score %d): %s", score, title[:50])
                        mark_seen(url, "pdf", title, source_name, status="filtered")
                        stats["pdf_rejected"] += 1
                        continue

                    # Override tags/summary with Ollama output
                    topics = list(set(base_tags + result.get("topics", [])))

                    pdf_data = {
                        "title": title,
                        "url": url,
                        "text": text,
                        "date_published": "unknown",
                    }

                    filepath = save_pdf_md(
                        pdf_data=pdf_data,
                        source_name=source_name,
                        folder=folder,
                        tags=topics,
                    )

                    # Patch frontmatter with Ollama summary
                    _patch_frontmatter(filepath, result.get("summary", ""))

                    mark_seen(url, "pdf", title, source_name, status="raw")
                    log.info("    Accepted (score %d): %s", score, filepath.name)
                    stats["pdf_accepted"] += 1
                    processed += 1

                except Exception as e:
                    log.error("    Error processing PDF %s: %s", url[:60], e)
                    stats["pdf_errors"] += 1


# ═══════════════════════════════════════════════════════════════════════════
# MAIN LOOP
# ═══════════════════════════════════════════════════════════════════════════

def new_cycle_stats() -> dict:
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "yt_backlog_checked": 0,
        "yt_backlog_accepted": 0,
        "yt_backlog_rejected": 0,
        "yt_frontier_checked": 0,
        "yt_frontier_accepted": 0,
        "yt_frontier_rejected": 0,
        "yt_errors": 0,
        "reddit_checked": 0,
        "reddit_accepted": 0,
        "reddit_rejected": 0,
        "reddit_errors": 0,
        "article_checked": 0,
        "article_accepted": 0,
        "article_rejected": 0,
        "article_errors": 0,
        "pdf_checked": 0,
        "pdf_accepted": 0,
        "pdf_rejected": 0,
        "pdf_errors": 0,
    }


def print_status(stats: dict, cycle: int):
    """Print a summary status line."""
    total_checked = (
        stats["yt_backlog_checked"]
        + stats["yt_frontier_checked"]
        + stats["reddit_checked"]
        + stats["article_checked"]
        + stats["pdf_checked"]
    )
    total_accepted = (
        stats["yt_backlog_accepted"]
        + stats["yt_frontier_accepted"]
        + stats["reddit_accepted"]
        + stats["article_accepted"]
        + stats["pdf_accepted"]
    )
    total_rejected = (
        stats["yt_backlog_rejected"]
        + stats["yt_frontier_rejected"]
        + stats["reddit_rejected"]
        + stats["article_rejected"]
        + stats["pdf_rejected"]
    )
    total_errors = stats["yt_errors"] + stats["reddit_errors"] + stats["article_errors"] + stats["pdf_errors"]

    log.info("═" * 60)
    log.info("CYCLE %d COMPLETE", cycle)
    log.info(
        "  YouTube:  backlog %d/%d accepted | frontier %d/%d accepted",
        stats["yt_backlog_accepted"],
        stats["yt_backlog_checked"],
        stats["yt_frontier_accepted"],
        stats["yt_frontier_checked"],
    )
    log.info(
        "  Reddit:   %d/%d accepted",
        stats["reddit_accepted"],
        stats["reddit_checked"],
    )
    log.info(
        "  Articles: %d/%d accepted",
        stats["article_accepted"],
        stats["article_checked"],
    )
    log.info(
        "  PDFs:     %d/%d accepted (%d rejected)",
        stats["pdf_accepted"],
        stats["pdf_checked"],
        stats["pdf_rejected"],
    )
    log.info(
        "  TOTALS:   checked=%d  accepted=%d  rejected=%d  errors=%d",
        total_checked,
        total_accepted,
        total_rejected,
        total_errors,
    )
    log.info("═" * 60)


def run_daemon(once: bool = False):
    """Main daemon loop."""
    log.info("╔══════════════════════════════════════════════════════════╗")
    log.info("║          HARVESTER DAEMON STARTING                     ║")
    log.info("╚══════════════════════════════════════════════════════════╝")

    # Verify Ollama is reachable
    try:
        resp = requests.get("http://localhost:11434/api/tags", timeout=5)
        resp.raise_for_status()
        models = [m["name"] for m in resp.json().get("models", [])]
        if not any(OLLAMA_MODEL in m for m in models):
            log.warning("Model %s not found in Ollama. Available: %s", OLLAMA_MODEL, models)
            log.warning("Run: ollama pull %s", OLLAMA_MODEL)
        else:
            log.info("Ollama connected. Model %s available.", OLLAMA_MODEL)
    except Exception:
        log.error("Cannot reach Ollama at %s. Is it running?", OLLAMA_URL)
        log.error("Start with: ollama serve")
        sys.exit(1)

    state = load_state()
    now = time.time()

    while not _shutdown:
        cycle_stats = new_cycle_stats()
        state["cycle_count"] = state.get("cycle_count", 0) + 1
        cycle = state["cycle_count"]
        now = time.time()

        log.info("\n── Cycle %d starting ──", cycle)

        # Expire stale research priorities (TTL > 3 days)
        try:
            priorities = load_priorities()
            if expire_priority_ttls(priorities):
                log.info("  Expired stale research priorities")
            if priorities.get("focus_topics") or priorities.get("focus_queries"):
                log.info("  Active priorities — topics: %s, queries: %d",
                         priorities.get("focus_topics", []),
                         len(priorities.get("focus_queries", [])))
        except Exception:
            log.warning("Failed to load research priorities: %s", traceback.format_exc())

        # Reddit sweep (every 15 min)
        if now - state.get("last_reddit_run", 0) >= REDDIT_INTERVAL or once:
            try:
                reddit_sweep(cycle_stats)
                state["last_reddit_run"] = time.time()
            except Exception:
                log.error("Reddit sweep crashed:\n%s", traceback.format_exc())

        if _shutdown:
            break

        # YouTube sweep (every 30 min)
        if now - state.get("last_yt_run", 0) >= YT_INTERVAL or once:
            try:
                yt_backlog(cycle_stats)
                if not _shutdown:
                    yt_frontier(state, cycle_stats)
                state["last_yt_run"] = time.time()
            except Exception:
                log.error("YouTube sweep crashed:\n%s", traceback.format_exc())

        if _shutdown:
            break

        # Article sweep (every 2 hours)
        if now - state.get("last_article_run", 0) >= ARTICLE_INTERVAL or once:
            try:
                article_sweep(cycle_stats)
                state["last_article_run"] = time.time()
            except Exception:
                log.error("Article sweep crashed:\n%s", traceback.format_exc())

        if _shutdown:
            break

        # PDF sweep (every 24 hours)
        if now - state.get("last_pdf_run", 0) >= PDF_INTERVAL or once:
            try:
                pdf_sweep(cycle_stats)
                state["last_pdf_run"] = time.time()
            except Exception:
                log.error("PDF sweep crashed:\n%s", traceback.format_exc())

        # Save state and stats
        save_state(state)
        cycle_stats["cycle"] = cycle
        append_stats(cycle_stats)
        print_status(cycle_stats, cycle)

        if once:
            log.info("Single cycle complete (--once mode). Exiting.")
            break

        # Sleep until next task is due
        next_reddit = state.get("last_reddit_run", 0) + REDDIT_INTERVAL
        next_yt = state.get("last_yt_run", 0) + YT_INTERVAL
        next_article = state.get("last_article_run", 0) + ARTICLE_INTERVAL
        next_pdf = state.get("last_pdf_run", 0) + PDF_INTERVAL
        sleep_until = min(next_reddit, next_yt, next_article, next_pdf)
        sleep_for = max(sleep_until - time.time(), 30)  # at least 30s

        log.info("Sleeping %.0f seconds until next task...", sleep_for)

        # Sleep in small increments so we can catch shutdown signals
        end_time = time.time() + sleep_for
        while time.time() < end_time and not _shutdown:
            time.sleep(min(5, end_time - time.time()))

    # Final state save
    save_state(state)
    log.info("Harvester shut down cleanly.")


def show_status():
    """Print last cycle stats."""
    if not STATS_FILE.exists():
        print("No stats yet. Run the harvester first.")
        return

    with open(STATS_FILE) as f:
        entries = json.load(f)

    if not entries:
        print("No stats entries found.")
        return

    last = entries[-1]
    print(f"\nLast cycle: {last.get('timestamp', 'unknown')}")
    print(f"  Cycle #: {last.get('cycle', '?')}")
    print(f"  YT backlog:  {last.get('yt_backlog_accepted', 0)}/{last.get('yt_backlog_checked', 0)} accepted")
    print(f"  YT frontier: {last.get('yt_frontier_accepted', 0)}/{last.get('yt_frontier_checked', 0)} accepted")
    print(f"  Reddit:      {last.get('reddit_accepted', 0)}/{last.get('reddit_checked', 0)} accepted")
    print(f"  Articles:    {last.get('article_accepted', 0)}/{last.get('article_checked', 0)} accepted")

    total_cycles = len(entries)
    total_accepted = sum(
        e.get("yt_backlog_accepted", 0)
        + e.get("yt_frontier_accepted", 0)
        + e.get("reddit_accepted", 0)
        + e.get("article_accepted", 0)
        for e in entries
    )
    print(f"\n  Total cycles: {total_cycles}")
    print(f"  Total accepted (all time): {total_accepted}")

    if STATE_FILE.exists():
        with open(STATE_FILE) as f:
            state = json.load(f)
        print(f"\n  Next YT frontier query: {YT_FRONTIER_QUERIES[state.get('yt_frontier_query_idx', 0) % len(YT_FRONTIER_QUERIES)]}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="PreMed Harvester Daemon")
    parser.add_argument("--once", action="store_true", help="Run one full cycle then exit")
    parser.add_argument("--status", action="store_true", help="Show last cycle stats and exit")
    args = parser.parse_args()

    if args.status:
        show_status()
    else:
        run_daemon(once=args.once)
