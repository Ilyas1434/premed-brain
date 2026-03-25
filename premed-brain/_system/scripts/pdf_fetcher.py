#!/usr/bin/env python3
"""
PDF Fetcher — Downloads and extracts text from PDFs for pre-med knowledge base.

Targets high-value PDF sources:
- AAMC official reports (MSAR, MCAT data, holistic review guides)
- School admissions handbooks (T20-T40 programs)
- Academic research on medical school admissions
- University pre-health advising PDFs

Uses Google search with "filetype:pdf" queries to find PDFs, downloads them,
extracts text using pdfplumber (primary) or PyPDF2 (fallback), and saves as
markdown with frontmatter.

Usage:
    python pdf_fetcher.py backlog    # Process all unseen PDFs from registry
    python pdf_fetcher.py frontier   # Check for new PDFs (not implemented yet)
"""

import argparse
import hashlib
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote_plus, urlparse

import requests

# Try to import PDF libraries (install if not available)
try:
    import pdfplumber
    HAS_PDFPLUMBER = True
except ImportError:
    HAS_PDFPLUMBER = False
    print("WARNING: pdfplumber not installed. Install with: pip install pdfplumber", file=sys.stderr)

try:
    import PyPDF2
    HAS_PYPDF2 = True
except ImportError:
    HAS_PYPDF2 = False
    print("WARNING: PyPDF2 not installed. Install with: pip install PyPDF2", file=sys.stderr)

# Shared utilities
sys.path.insert(0, str(Path(__file__).resolve().parent))
from yt_utils import VAULT_ROOT, is_seen, mark_seen, slugify, load_registry

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}
PDF_DOWNLOAD_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/pdf,*/*",
}
REQUEST_DELAY = 3
GOOGLE_SEARCH_DELAY = 5  # Longer delay for Google searches to avoid rate limiting
MAX_PER_RUN = 5

# Google Custom Search API (free tier: 100 queries/day)
# For now, use direct Google search scraping (less reliable but no API key needed)
GOOGLE_SEARCH_URL = "https://www.google.com/search"

# PDF storage
PDF_DIR = VAULT_ROOT / "sources" / "pdfs"
PDF_DIR.mkdir(parents=True, exist_ok=True)


def search_google_pdfs(query: str, max_results: int = 10) -> list[str]:
    """
    Search Google for PDFs using a query. Returns list of PDF URLs.

    Uses BeautifulSoup for more robust parsing, retry logic with backoff,
    and better User-Agent headers to avoid blocking.

    NOTE: This is a scraper and may be unreliable. For production,
    use Google Custom Search API with SEARCH_ENGINE_ID and API_KEY.
    """
    print(f"  Searching Google for: {query}")

    # Ensure filetype:pdf is in the query
    if "filetype:pdf" not in query.lower():
        query = f"{query} filetype:pdf"

    params = {
        "q": query,
        "num": max_results,
    }

    # Retry with exponential backoff
    for attempt in range(3):
        time.sleep(GOOGLE_SEARCH_DELAY * (attempt + 1))  # Increasing delay per attempt

        try:
            resp = requests.get(GOOGLE_SEARCH_URL, params=params, headers=HEADERS, timeout=30)
            if resp.status_code == 429:
                print(f"  Google rate limited (429). Attempt {attempt + 1}/3, backing off...", file=sys.stderr)
                time.sleep(30 * (attempt + 1))
                continue
            if resp.status_code == 403:
                print(f"  Google blocked request (403). Attempt {attempt + 1}/3, backing off...", file=sys.stderr)
                time.sleep(30 * (attempt + 1))
                continue
            resp.raise_for_status()
            break
        except requests.RequestException as e:
            print(f"  Google search failed (attempt {attempt + 1}/3): {e}", file=sys.stderr)
            if attempt < 2:
                time.sleep(10 * (attempt + 1))
                continue
            return []
    else:
        print(f"  Google search exhausted all retries for: {query}", file=sys.stderr)
        return []

    # Parse with BeautifulSoup for more robust extraction
    pdf_urls = []

    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(resp.text, "html.parser")

        # Method 1: Look for links in search result anchors
        for a_tag in soup.find_all("a", href=True):
            href = a_tag["href"]

            # Google wraps results in /url?q=ACTUAL_URL&... redirects
            if "/url?q=" in href:
                # Extract the actual URL from Google's redirect
                url_match = re.search(r"/url\?q=(https?://[^&]+)", href)
                if url_match:
                    actual_url = requests.utils.unquote(url_match.group(1))
                    if actual_url.lower().endswith(".pdf") and "google.com" not in actual_url:
                        if actual_url not in pdf_urls:
                            pdf_urls.append(actual_url)

            # Direct PDF links (less common but possible)
            elif href.lower().endswith(".pdf") and href.startswith("http"):
                if "google.com" not in href and href not in pdf_urls:
                    pdf_urls.append(href)
    except ImportError:
        # Fallback: regex-based extraction if BeautifulSoup not available
        pass

    # Fallback method: regex patterns (covers edge cases)
    if not pdf_urls:
        # Pattern 1: Google redirect URLs
        redirect_pattern = re.compile(r'/url\?q=(https?://[^&"]+\.pdf)', re.IGNORECASE)
        for match in redirect_pattern.findall(resp.text):
            url = requests.utils.unquote(match)
            if "google.com" not in url and url not in pdf_urls:
                pdf_urls.append(url)

        # Pattern 2: Direct PDF links in href attributes
        direct_pattern = re.compile(r'href="(https?://[^"]+\.pdf)"', re.IGNORECASE)
        for url in direct_pattern.findall(resp.text):
            if "google.com" not in url and url not in pdf_urls:
                pdf_urls.append(url)

    print(f"  Found {len(pdf_urls)} PDF URLs")
    return pdf_urls[:max_results]


def download_pdf(url: str) -> bytes | None:
    """Download a PDF from URL. Returns PDF bytes or None on failure."""
    print(f"  Downloading: {url}")

    time.sleep(REQUEST_DELAY)

    try:
        resp = requests.get(url, headers=PDF_DOWNLOAD_HEADERS, timeout=60)
        resp.raise_for_status()

        # Verify it's actually a PDF
        content_type = resp.headers.get("Content-Type", "")
        if "application/pdf" not in content_type and not url.lower().endswith(".pdf"):
            print(f"  Not a PDF (Content-Type: {content_type})", file=sys.stderr)
            return None

        return resp.content

    except requests.RequestException as e:
        print(f"  Download failed: {e}", file=sys.stderr)
        return None


def extract_text_pdfplumber(pdf_bytes: bytes) -> str:
    """Extract text from PDF using pdfplumber (preferred method)."""
    import io

    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            text_parts = []
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)

            return "\n\n".join(text_parts)

    except Exception as e:
        print(f"  pdfplumber extraction failed: {e}", file=sys.stderr)
        return ""


def extract_text_pypdf2(pdf_bytes: bytes) -> str:
    """Extract text from PDF using PyPDF2 (fallback method)."""
    import io

    try:
        reader = PyPDF2.PdfReader(io.BytesIO(pdf_bytes))
        text_parts = []

        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)

        return "\n\n".join(text_parts)

    except Exception as e:
        print(f"  PyPDF2 extraction failed: {e}", file=sys.stderr)
        return ""


def extract_text_from_pdf(pdf_bytes: bytes) -> str:
    """Extract text from PDF bytes using available library."""
    if HAS_PDFPLUMBER:
        text = extract_text_pdfplumber(pdf_bytes)
        if text.strip():
            return text

    if HAS_PYPDF2:
        text = extract_text_pypdf2(pdf_bytes)
        if text.strip():
            return text

    print("  ERROR: No PDF extraction library available or extraction failed", file=sys.stderr)
    return ""


def guess_title_from_text(text: str) -> str:
    """Try to extract a title from PDF text (first non-empty line)."""
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    if lines:
        # First line is often the title
        return lines[0][:200]  # Limit length
    return "Untitled PDF"


def save_pdf_md(pdf_data: dict, source_name: str, folder: str, tags: list[str]) -> Path:
    """Save PDF content as markdown with frontmatter."""
    title = pdf_data.get("title", "Untitled PDF")
    safe_title = title.replace('"', '\\"')
    url = pdf_data["url"]
    date_published = pdf_data.get("date_published", "unknown")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    safe_source = source_name.replace('"', '\\"')
    topics_str = json.dumps(tags)

    # Generate summary (first 300 chars of text)
    text = pdf_data["text"]
    summary_text = re.sub(r"\s+", " ", text[:500]).strip()
    summary = summary_text[:300] + "..." if len(summary_text) > 300 else summary_text
    safe_summary = summary.replace('"', '\\"')

    frontmatter = f"""---
title: "{safe_title}"
source: "{safe_source}"
url: "{url}"
date_published: {date_published}
date_ingested: {now}
topics: {topics_str}
summary: "{safe_summary}"
status: raw
content_type: pdf
---"""

    # Use source-specific subfolder
    source_slug = slugify(source_name)
    dest_dir = VAULT_ROOT / folder / source_slug
    dest_dir.mkdir(parents=True, exist_ok=True)

    # Generate filename from title
    title_slug = slugify(title)
    filepath = dest_dir / f"{title_slug}.md"

    # If file exists, append hash to make unique
    if filepath.exists():
        url_hash = hashlib.md5(url.encode()).hexdigest()[:8]
        filepath = dest_dir / f"{title_slug}-{url_hash}.md"

    content = f"{frontmatter}\n\n# {title}\n\n{text}\n"

    with open(filepath, "w") as f:
        f.write(content)

    return filepath


def run_backlog(source_name: str | None = None, limit: int = MAX_PER_RUN):
    """MODE 1 — BACKLOG: Search for PDFs using registry queries and download unseen ones."""
    if not HAS_PDFPLUMBER and not HAS_PYPDF2:
        print("ERROR: No PDF extraction library installed. Install pdfplumber or PyPDF2.", file=sys.stderr)
        print("  pip install pdfplumber PyPDF2")
        sys.exit(1)

    registry = load_registry()
    pdf_sources = registry.get("pdfs", {}).get("sources", [])

    if not pdf_sources:
        print("No PDF sources configured in registry.json", file=sys.stderr)
        print("Add PDF sources to _system/registry.json under 'pdfs.sources'")
        sys.exit(1)

    if source_name:
        pdf_sources = [s for s in pdf_sources if s["name"].lower() == source_name.lower()]
        if not pdf_sources:
            print(f"Source '{source_name}' not found in registry.", file=sys.stderr)
            available = ", ".join(s["name"] for s in registry["pdfs"]["sources"])
            print(f"Available: {available}")
            sys.exit(1)

    total = 0
    print(f"{'='*60}")
    print(f"PDF BACKLOG")
    print(f"{'='*60}")

    for source in pdf_sources:
        print(f"\n--- {source['name']} ---")
        search_queries = source.get("search_queries", [])
        tags = source.get("tags", [])
        folder = source.get("folder", "sources/pdfs")

        if not search_queries:
            print("  No search queries defined. Skipping.")
            continue

        processed = 0

        for query in search_queries:
            if processed >= limit:
                break

            print(f"\n  Query: {query}")

            # Search for PDFs
            pdf_urls = search_google_pdfs(query, max_results=10)

            if not pdf_urls:
                print("  No PDFs found.")
                continue

            # Filter to unseen
            unseen = [url for url in pdf_urls if not is_seen(url)]
            print(f"  {len(unseen)} unseen PDFs.")

            if not unseen:
                continue

            # Process batch
            batch = unseen[:limit - processed]

            for i, url in enumerate(batch, 1):
                print(f"\n  [{i}/{len(batch)}] {url}")

                if is_seen(url):
                    print("    Already seen, skipping.")
                    continue

                # Download PDF
                pdf_bytes = download_pdf(url)
                if not pdf_bytes:
                    print("    Failed to download, marking as error.")
                    mark_seen(url, "pdf", url, source["name"], status="error")
                    continue

                # Extract text
                print("    Extracting text...")
                text = extract_text_from_pdf(pdf_bytes)

                if not text or len(text.strip()) < 100:
                    print(f"    Text too short ({len(text)} chars), marking as error.")
                    mark_seen(url, "pdf", url, source["name"], status="error")
                    continue

                # Guess title from text
                title = guess_title_from_text(text)
                print(f"    Title: {title[:60]}")

                # Save markdown
                pdf_data = {
                    "title": title,
                    "url": url,
                    "text": text,
                    "date_published": "unknown",
                }

                filepath = save_pdf_md(
                    pdf_data=pdf_data,
                    source_name=source["name"],
                    folder=folder,
                    tags=tags,
                )
                print(f"    Saved: {filepath.relative_to(VAULT_ROOT)}")

                mark_seen(url, "pdf", title, source["name"], status="raw")
                processed += 1

        total += processed
        print(f"\n  {source['name']}: {processed} PDFs saved.")

    print(f"\n{'='*60}")
    print(f"BACKLOG COMPLETE: {total} PDFs saved.")
    print(f"{'='*60}")
    return total


def scan_local_pdfs(limit: int = MAX_PER_RUN) -> int:
    """
    Scan the vault root and all subdirectories for .pdf files that haven't
    been processed yet. Extract text and save as markdown in sources/pdfs/.
    """
    if not HAS_PDFPLUMBER and not HAS_PYPDF2:
        print("ERROR: No PDF extraction library installed. Install pdfplumber or PyPDF2.", file=sys.stderr)
        return 0

    print(f"{'='*60}")
    print(f"LOCAL PDF SCAN")
    print(f"{'='*60}")

    # Find all .pdf files in the vault
    pdf_files = list(VAULT_ROOT.rglob("*.pdf"))
    print(f"  Found {len(pdf_files)} .pdf files in vault")

    processed = 0
    for pdf_path in pdf_files:
        if processed >= limit:
            break

        # Use a local:// URL scheme for dedup tracking
        local_url = f"local://{pdf_path.relative_to(VAULT_ROOT)}"

        if is_seen(local_url):
            continue

        print(f"\n  Processing local PDF: {pdf_path.relative_to(VAULT_ROOT)}")

        try:
            pdf_bytes = pdf_path.read_bytes()
        except Exception as e:
            print(f"    Failed to read file: {e}", file=sys.stderr)
            mark_seen(local_url, "pdf", str(pdf_path.name), "local-upload", status="error")
            continue

        # Extract text
        print("    Extracting text...")
        text = extract_text_from_pdf(pdf_bytes)

        if not text or len(text.strip()) < 100:
            print(f"    Text too short ({len(text)} chars), marking as error.")
            mark_seen(local_url, "pdf", str(pdf_path.name), "local-upload", status="error")
            continue

        # Derive title from filename (strip extension and clean up)
        title = pdf_path.stem
        # Clean up common filename patterns: remove trailing "-1", leading numbering
        title = re.sub(r"-\d+$", "", title)  # Remove trailing "-1" etc
        title = re.sub(r"^\d+\s*[-_]\s*", "", title)  # Remove leading "002 - " etc
        title = title.replace("-", " ").replace("_", " ").strip()
        if not title:
            title = guess_title_from_text(text)

        print(f"    Title: {title[:60]}")

        # Save as markdown in sources/pdfs/
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        safe_title = title.replace('"', '\\"')
        summary_text = re.sub(r"\s+", " ", text[:500]).strip()
        summary = summary_text[:300] + "..." if len(summary_text) > 300 else summary_text
        safe_summary = summary.replace('"', '\\"')

        frontmatter = f"""---
title: "{safe_title}"
source: "local-upload"
url: "{local_url}"
original_path: "{pdf_path.relative_to(VAULT_ROOT)}"
date_ingested: {now}
topics: ["local-pdf"]
summary: "{safe_summary}"
status: "raw"
content_type: pdf
---"""

        dest_dir = PDF_DIR / "local-uploads"
        dest_dir.mkdir(parents=True, exist_ok=True)

        title_slug = slugify(title)
        filepath = dest_dir / f"{title_slug}.md"

        # If file exists, append hash to make unique
        if filepath.exists():
            file_hash = hashlib.md5(str(pdf_path).encode()).hexdigest()[:8]
            filepath = dest_dir / f"{title_slug}-{file_hash}.md"

        content = f"{frontmatter}\n\n# {title}\n\n{text}\n"
        with open(filepath, "w") as f:
            f.write(content)

        print(f"    Saved: {filepath.relative_to(VAULT_ROOT)}")

        mark_seen(local_url, "pdf", title, "local-upload", status="raw")
        processed += 1

    print(f"\n{'='*60}")
    print(f"LOCAL SCAN COMPLETE: {processed} PDFs processed.")
    print(f"{'='*60}")
    return processed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fetch pre-med PDFs from search results")
    parser.add_argument("mode", choices=["backlog", "local"], help="backlog (search) or local (scan vault for PDFs)")
    parser.add_argument("--source", type=str, help="Process specific source by name")
    parser.add_argument("--limit", type=int, default=MAX_PER_RUN, help=f"Max PDFs per source (default: {MAX_PER_RUN})")
    args = parser.parse_args()

    if args.mode == "backlog":
        run_backlog(source_name=args.source, limit=args.limit)
    elif args.mode == "local":
        scan_local_pdfs(limit=args.limit)
