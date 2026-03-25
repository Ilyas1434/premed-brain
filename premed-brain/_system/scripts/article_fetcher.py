#!/usr/bin/env python3
"""Article fetcher for pre-med blog sources. Uses sitemaps for backlog, blog pages for frontier."""

import argparse
import json
import re
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup, Comment

sys.path.insert(0, str(Path(__file__).resolve().parent))
from yt_utils import VAULT_ROOT, is_seen, mark_seen, slugify, load_registry

HEADERS = {
    "User-Agent": "PreMedBrain/1.0 (research project)",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}
REQUEST_DELAY = 2
MAX_PER_RUN = 5

# Tags to strip from article body
STRIP_TAGS = {"script", "style", "nav", "footer", "header", "aside", "form", "iframe", "noscript"}
STRIP_CLASSES = {
    "sidebar", "widget", "nav", "menu", "footer", "header", "comment",
    "share", "social", "related", "newsletter", "popup", "modal", "ad",
    "cookie", "banner", "cta", "signup",
}

# Site-specific config for extracting article content
SITE_CONFIGS = {
    "shemmassianconsulting.com": {
        "body_selector": "article",
        "fallback_selector": ".blog-item-content",
        "title_selector": "h1",
        "link_selector": "article a[href*='/blog/']",
        "blog_url_pattern": "/blog/",
        "sitemap_url": "https://www.shemmassianconsulting.com/sitemap.xml",
    },
    "medschoolinsiders.com": {
        "body_selector": ".entry-content",
        "fallback_selector": ".elementor-widget-text-editor",
        "title_selector": "h1.entry-title, h1.elementor-heading-title, h1",
        "link_selector": ".elementor-post__title a, article a",
        "blog_url_pattern": "/",
        "sitemap_url": "https://medschoolinsiders.com/sitemap.xml",
        # Only scrape pre-med category articles
        "url_filter": lambda url: "/pre-med/" in url or "/medical-student/" in url,
        # Use WordPress REST API instead of scraping (site is JS-rendered)
        "wp_api": True,
        "wp_api_url": "https://medschoolinsiders.com/wp-json/wp/v2/posts",
    },
}


def safe_request(url: str, timeout: int = 30) -> requests.Response | None:
    """Make an HTTP GET with retry on 429, graceful handling of 403."""
    for attempt in range(2):
        try:
            time.sleep(REQUEST_DELAY)
            resp = requests.get(url, headers=HEADERS, timeout=timeout)
            if resp.status_code == 429:
                if attempt == 0:
                    print(f"    Rate limited (429). Backing off 30s...")
                    time.sleep(30)
                    continue
                print(f"    Still rate limited. Skipping {url}", file=sys.stderr)
                return None
            if resp.status_code == 403:
                print(f"    Forbidden (403): {url}", file=sys.stderr)
                return None
            if resp.status_code == 404:
                print(f"    Not found (404): {url}", file=sys.stderr)
                return None
            resp.raise_for_status()
            return resp
        except requests.RequestException as e:
            if attempt == 0:
                print(f"    Request error: {e}. Retrying...", file=sys.stderr)
                continue
            print(f"    Request failed: {e}", file=sys.stderr)
            return None
    return None


def get_site_config(url: str) -> dict | None:
    """Look up site-specific scraping config by domain."""
    domain = urlparse(url).netloc.replace("www.", "")
    return SITE_CONFIGS.get(domain)


def fetch_sitemap_urls(sitemap_url: str, blog_pattern: str = "/blog/",
                       url_filter=None) -> list[dict]:
    """Fetch and parse an XML sitemap. Returns list of {url, lastmod}."""
    resp = safe_request(sitemap_url)
    if not resp:
        return []

    try:
        root = ET.fromstring(resp.content)
    except ET.ParseError as e:
        print(f"    Sitemap parse error: {e}", file=sys.stderr)
        return []

    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    urls = []

    for url_elem in root.findall(".//sm:url", ns):
        loc = url_elem.find("sm:loc", ns)
        lastmod = url_elem.find("sm:lastmod", ns)
        if loc is None:
            continue
        url = loc.text.strip()
        if blog_pattern and blog_pattern not in url:
            continue
        if url_filter and not url_filter(url):
            continue
        # Skip the main blog listing page itself
        parsed = urlparse(url)
        if parsed.path.rstrip("/") in ("/blog", ""):
            continue
        urls.append({
            "url": url,
            "lastmod": lastmod.text.strip() if lastmod is not None else None,
        })

    return urls


def extract_links_from_blog_page(blog_url: str, config: dict) -> list[str]:
    """Extract article links from a blog listing page (for frontier mode)."""
    resp = safe_request(blog_url)
    if not resp:
        return []

    soup = BeautifulSoup(resp.text, "html.parser")
    links = []
    seen = set()

    for a_tag in soup.select(config["link_selector"]):
        href = a_tag.get("href", "")
        if not href:
            continue
        # Make absolute
        if href.startswith("/"):
            parsed = urlparse(blog_url)
            href = f"{parsed.scheme}://{parsed.netloc}{href}"
        # Filter to blog articles only
        if config["blog_url_pattern"] not in href:
            continue
        url_filter = config.get("url_filter")
        if url_filter and not url_filter(href):
            continue
        # Skip the listing page itself
        parsed_href = urlparse(href)
        if parsed_href.path.rstrip("/") in ("/blog", ""):
            continue
        if href not in seen:
            seen.add(href)
            links.append(href)

    return links


def should_strip_element(tag) -> bool:
    """Check if an element should be stripped (nav, ads, sidebar, etc.)."""
    if tag.name in STRIP_TAGS:
        return True
    if not hasattr(tag, "attrs") or tag.attrs is None:
        return False
    classes = tag.get("class") or []
    tag_id = (tag.get("id") or "").lower()
    for cls in classes:
        cls_lower = cls.lower()
        if any(s in cls_lower for s in STRIP_CLASSES):
            return True
    if any(s in tag_id for s in STRIP_CLASSES):
        return True
    return False


def html_to_markdown(soup_element) -> str:
    """Convert a BeautifulSoup element to clean markdown text."""
    # Remove unwanted elements
    for tag in soup_element.find_all(True):
        if should_strip_element(tag):
            tag.decompose()
    # Remove HTML comments
    for comment in soup_element.find_all(string=lambda text: isinstance(text, Comment)):
        comment.extract()

    lines = []
    handled = set()

    skipped_first_h1 = False
    for elem in soup_element.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "blockquote"]):
        if id(elem) in handled:
            continue
        handled.add(id(elem))
        text = elem.get_text(separator=" ", strip=True)
        if not text:
            continue

        if elem.name == "h1" and not skipped_first_h1:
            skipped_first_h1 = True
            continue

        if elem.name in ("h1", "h2", "h3", "h4", "h5", "h6"):
            level = int(elem.name[1])
            lines.append(f"\n{'#' * level} {text}\n")
        elif elem.name == "p":
            lines.append(f"\n{text}\n")
        elif elem.name == "li":
            lines.append(f"- {text}")
        elif elem.name == "blockquote":
            lines.append(f"\n> {text}\n")

    # Deduplicate consecutive identical lines
    result = []
    prev = ""
    for line in lines:
        stripped = line.strip()
        if stripped and stripped != prev:
            result.append(line)
            prev = stripped

    return "\n".join(result).strip()


def extract_json_ld(soup: BeautifulSoup) -> dict:
    """Extract Article schema.org JSON-LD data if present."""
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string)
            # Handle @graph arrays
            if isinstance(data, dict) and "@graph" in data:
                for item in data["@graph"]:
                    if item.get("@type") in ("Article", "BlogPosting"):
                        return item
            if isinstance(data, dict) and data.get("@type") in ("Article", "BlogPosting"):
                return data
            if isinstance(data, list):
                for item in data:
                    if isinstance(item, dict) and item.get("@type") in ("Article", "BlogPosting"):
                        return item
        except (json.JSONDecodeError, TypeError):
            continue
    return {}


def fetch_article_wp_api(url: str, config: dict) -> dict | None:
    """Fetch article content via WordPress REST API (for JS-rendered sites)."""
    # Extract the slug from the URL path
    parsed = urlparse(url)
    slug = parsed.path.rstrip("/").split("/")[-1]
    if not slug:
        return None

    api_url = config["wp_api_url"]
    time.sleep(REQUEST_DELAY)
    try:
        resp = requests.get(
            api_url,
            params={"slug": slug, "per_page": 1, "_fields": "title,content,date,link"},
            headers=HEADERS,
            timeout=30,
        )
        if resp.status_code != 200:
            print(f"    WP API returned {resp.status_code} for slug '{slug}'", file=sys.stderr)
            return None
        posts = resp.json()
        if not posts:
            print(f"    WP API returned no results for slug '{slug}'", file=sys.stderr)
            return None
    except requests.RequestException as e:
        print(f"    WP API error: {e}", file=sys.stderr)
        return None

    post = posts[0]
    title = BeautifulSoup(post["title"]["rendered"], "html.parser").get_text(strip=True)
    content_html = post.get("content", {}).get("rendered", "")

    if not content_html:
        print(f"    WP API returned empty content for '{slug}'", file=sys.stderr)
        return None

    body_soup = BeautifulSoup(content_html, "html.parser")
    body_md = html_to_markdown(body_soup)

    if len(body_md) < 100:
        print(f"    Article body too short ({len(body_md)} chars), skipping", file=sys.stderr)
        return None

    # Parse date
    raw_date = post.get("date", "")
    date_published = raw_date[:10] if len(raw_date) >= 10 else "unknown"

    summary_text = re.sub(r"#+\s*[^\n]+", "", body_md)
    summary_text = re.sub(r"\n+", " ", summary_text).strip()
    sentences = re.split(r"(?<=[.!?])\s+", summary_text[:1500])
    summary = " ".join(sentences[:3]).strip()[:300]

    return {
        "title": title,
        "url": url,
        "body": body_md,
        "date_published": date_published,
        "summary": summary,
    }


def fetch_article(url: str, config: dict) -> dict | None:
    """Fetch and parse a single article page. Returns article data or None."""
    # Use WP REST API for sites that are JS-rendered
    if config.get("wp_api"):
        return fetch_article_wp_api(url, config)

    resp = safe_request(url)
    if not resp:
        return None

    soup = BeautifulSoup(resp.text, "html.parser")

    # Extract title
    title_elem = soup.select_one(config["title_selector"])
    title = title_elem.get_text(strip=True) if title_elem else "Untitled"

    # Extract article body
    body_elem = soup.select_one(config["body_selector"])
    if not body_elem:
        body_elem = soup.select_one(config.get("fallback_selector", "main"))
    if not body_elem:
        body_elem = soup.select_one("main, .content, #content")
    if not body_elem:
        print(f"    Could not find article body for {url}", file=sys.stderr)
        return None

    body_md = html_to_markdown(body_elem)
    if len(body_md) < 100:
        print(f"    Article body too short ({len(body_md)} chars), skipping", file=sys.stderr)
        return None

    # Extract metadata from JSON-LD
    json_ld = extract_json_ld(soup)
    date_published = "unknown"
    if json_ld.get("datePublished"):
        raw_date = json_ld["datePublished"]
        # Parse various date formats
        for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
            try:
                dt = datetime.strptime(raw_date[:19], fmt[:len(raw_date[:19])+2].replace("%z",""))
                date_published = dt.strftime("%Y-%m-%d")
                break
            except ValueError:
                continue
        if date_published == "unknown" and len(raw_date) >= 10:
            date_published = raw_date[:10]

    # Generate a summary from first paragraph-like text in body
    summary_text = re.sub(r"#+\s*[^\n]+", "", body_md)  # strip headings
    summary_text = re.sub(r"\n+", " ", summary_text).strip()
    sentences = re.split(r"(?<=[.!?])\s+", summary_text[:1500])
    summary = " ".join(sentences[:3]).strip()[:300]

    return {
        "title": title,
        "url": url,
        "body": body_md,
        "date_published": date_published,
        "summary": summary,
    }


def save_article_md(article: dict, source_name: str, folder: str, mode: str,
                    tags: list[str]) -> Path:
    """Save article as markdown with YAML frontmatter."""
    safe_title = article["title"].replace('"', '\\"')
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    safe_source = source_name.replace('"', '\\"')
    safe_summary = article["summary"].replace('"', '\\"')
    topics_str = json.dumps(tags)

    frontmatter = f"""---
title: "{safe_title}"
source: "{safe_source}"
url: "{article['url']}"
date_published: {article['date_published']}
date_ingested: {now}
mode: {mode}
topics: {topics_str}
summary: "{safe_summary}"
status: raw
---"""

    # Use source-specific subfolder
    source_slug = slugify(source_name)
    dest_dir = VAULT_ROOT / folder / source_slug
    dest_dir.mkdir(parents=True, exist_ok=True)

    article_slug = slugify(article["title"])
    filepath = dest_dir / f"{article_slug}.md"

    content = f"{frontmatter}\n\n# {article['title']}\n\n{article['body']}\n"
    with open(filepath, "w") as f:
        f.write(content)

    return filepath


def run_backlog(source_name: str | None = None, limit: int = MAX_PER_RUN):
    """MODE 1 — BACKLOG: Crawl sitemaps for older articles, process oldest-first."""
    registry = load_registry()
    blogs = registry["articles"]["blogs"]

    if source_name:
        blogs = [b for b in blogs if b["name"].lower() == source_name.lower()]
        if not blogs:
            print(f"Source '{source_name}' not found in registry.", file=sys.stderr)
            available = ", ".join(b["name"] for b in registry["articles"]["blogs"])
            print(f"Available: {available}")
            sys.exit(1)

    total = 0
    print(f"{'='*60}")
    print(f"ARTICLE BACKLOG")
    print(f"{'='*60}")

    for blog in blogs:
        print(f"\n--- {blog['name']} ---")
        config = get_site_config(blog["url"])
        if not config:
            print(f"  No site config for {blog['url']}. Skipping.")
            continue

        # Fetch sitemap
        print(f"  Fetching sitemap: {config['sitemap_url']}")
        sitemap_urls = fetch_sitemap_urls(
            config["sitemap_url"],
            blog_pattern=config["blog_url_pattern"],
            url_filter=config.get("url_filter"),
        )
        print(f"  Found {len(sitemap_urls)} article URLs in sitemap.")

        if not sitemap_urls:
            continue

        # Sort by lastmod ascending (oldest first), unknowns at the end
        sitemap_urls.sort(key=lambda x: x["lastmod"] or "9999-99-99")

        # Filter to unseen
        unseen = [u for u in sitemap_urls if not is_seen(u["url"])]
        print(f"  {len(unseen)} unseen articles.")

        if not unseen:
            print(f"  All articles already processed!")
            continue

        batch = unseen[:limit]
        processed = 0

        for i, entry in enumerate(batch, 1):
            url = entry["url"]
            print(f"\n  [{i}/{len(batch)}] {url}")

            # Double-check dedup
            if is_seen(url):
                print(f"    Already seen, skipping.")
                continue

            article = fetch_article(url, config)
            if not article:
                print(f"    Failed to fetch, marking as error.")
                mark_seen(url, "article", url, blog["name"], status="error")
                continue

            print(f"    Title: {article['title'][:60]}")
            print(f"    Published: {article['date_published']}")

            filepath = save_article_md(
                article=article,
                source_name=blog["name"],
                folder=blog["folder"],
                mode="backlog",
                tags=blog.get("tags", []),
            )
            print(f"    Saved: {filepath.relative_to(VAULT_ROOT)}")

            mark_seen(url, "article", article["title"], blog["name"], status="raw")
            processed += 1

        total += processed
        print(f"\n  {blog['name']}: {processed} articles saved.")

    print(f"\n{'='*60}")
    print(f"BACKLOG COMPLETE: {total} articles saved.")
    print(f"{'='*60}")
    return total


def run_frontier(source_name: str | None = None, limit: int = MAX_PER_RUN):
    """MODE 2 — FRONTIER: Check blog listing pages for new posts."""
    registry = load_registry()
    blogs = registry["articles"]["blogs"]

    if source_name:
        blogs = [b for b in blogs if b["name"].lower() == source_name.lower()]
        if not blogs:
            print(f"Source '{source_name}' not found in registry.", file=sys.stderr)
            available = ", ".join(b["name"] for b in registry["articles"]["blogs"])
            print(f"Available: {available}")
            sys.exit(1)

    total = 0
    print(f"{'='*60}")
    print(f"ARTICLE FRONTIER")
    print(f"{'='*60}")

    for blog in blogs:
        print(f"\n--- {blog['name']} ---")
        config = get_site_config(blog["url"])
        if not config:
            print(f"  No site config for {blog['url']}. Skipping.")
            continue

        # Fetch links from the main blog page
        print(f"  Checking blog page: {blog['url']}")
        links = extract_links_from_blog_page(blog["url"], config)
        print(f"  Found {len(links)} article links.")

        # Filter to unseen
        unseen = [url for url in links if not is_seen(url)]
        print(f"  {len(unseen)} new articles.")

        if not unseen:
            print(f"  No new articles.")
            continue

        batch = unseen[:limit]
        processed = 0

        for i, url in enumerate(batch, 1):
            print(f"\n  [{i}/{len(batch)}] {url}")

            if is_seen(url):
                print(f"    Already seen, skipping.")
                continue

            article = fetch_article(url, config)
            if not article:
                print(f"    Failed to fetch, marking as error.")
                mark_seen(url, "article", url, blog["name"], status="error")
                continue

            print(f"    Title: {article['title'][:60]}")

            filepath = save_article_md(
                article=article,
                source_name=blog["name"],
                folder=blog["folder"],
                mode="frontier",
                tags=blog.get("tags", []),
            )
            print(f"    Saved: {filepath.relative_to(VAULT_ROOT)}")

            mark_seen(url, "article", article["title"], blog["name"], status="raw")
            processed += 1

        total += processed
        print(f"\n  {blog['name']}: {processed} articles saved.")

    print(f"\n{'='*60}")
    print(f"FRONTIER COMPLETE: {total} articles saved.")
    print(f"{'='*60}")
    return total


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fetch pre-med blog articles")
    parser.add_argument("mode", choices=["backlog", "frontier"], help="backlog (sitemap) or frontier (new posts)")
    parser.add_argument("--source", type=str, help="Process specific source by name")
    parser.add_argument("--limit", type=int, default=MAX_PER_RUN, help=f"Max articles per source (default: {MAX_PER_RUN})")
    args = parser.parse_args()

    if args.mode == "backlog":
        run_backlog(source_name=args.source, limit=args.limit)
    else:
        run_frontier(source_name=args.source, limit=args.limit)
