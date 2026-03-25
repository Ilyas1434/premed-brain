# PDF Pipeline Fixes — 2026-03-21

## Problem Summary

The PDF ingestion pipeline existed in code but was non-functional after 84 harvester cycles:
- `sources/pdfs/` contained only empty README.md placeholders
- Google search scraping was fragile and producing no results
- Downloaded PDFs skipped Ollama relevance filtering
- The processor never saw PDF sources (because none existed)
- Research priority boosted queries were not applied to PDF searches
- Local PDFs dropped into the vault (e.g., the MSAR PDF at vault root) were ignored

## Changes Made

### Fix 1: Local PDF Scanning — `pdf_fetcher.py`

**New function: `scan_local_pdfs(limit)`**

- Scans the vault root and all subdirectories for `.pdf` files using `VAULT_ROOT.rglob("*.pdf")`
- Checks each against `dedup.db` using a `local://` URL scheme (e.g., `local://MSAR002 - MSAR Premed Course Requirements-1.pdf`)
- For unprocessed PDFs:
  - Reads raw bytes from disk
  - Extracts text using pdfplumber (primary) or PyPDF2 (fallback) -- same extraction code already in the file
  - Derives title from filename (strips trailing `-1`, leading numbering like `002 - `, replaces dashes/underscores with spaces)
  - Saves as markdown in `sources/pdfs/local-uploads/` with frontmatter including `source: "local-upload"`, `original_path`, `status: "raw"`, and `content_type: pdf`
  - Marks as seen in dedup.db
- Also added `"local"` as a CLI mode (`python pdf_fetcher.py local`)

This will immediately pick up the MSAR PDF at the vault root: `MSAR002 - MSAR Premed Course Requirements-1.pdf`

### Fix 2: Ollama Filter for PDFs — `harvester.py`

**Rewrote `pdf_sweep()` from subprocess call to direct integration**

The old `pdf_sweep()` ran `pdf_fetcher.py backlog` as a subprocess and only counted output lines. PDFs were never filtered through Ollama.

The new `pdf_sweep()`:
- **Phase 1: Local PDF scan** -- calls `scan_local_pdfs(limit=10)` to ingest any PDFs dropped into the vault
- **Phase 2: Search-based ingestion with Ollama filtering** -- for each PDF source in the registry:
  - Searches Google for PDFs using registry queries + boosted priority queries
  - Downloads unseen PDFs
  - Extracts text
  - Passes content through `ollama_filter()` (same function used by articles, reddit, youtube)
  - Only saves PDFs with relevance score >= 3
  - Patches frontmatter with Ollama-generated summary
  - Tags are merged from registry base tags + Ollama-detected topics

**Import changes:** Added direct imports from `pdf_fetcher` instead of subprocess execution:
```python
from pdf_fetcher import (
    search_google_pdfs, download_pdf, extract_text_from_pdf,
    guess_title_from_text, save_pdf_md, scan_local_pdfs, PDF_DIR,
)
```

**Stats tracking:** Added `pdf_checked` and `pdf_rejected` to `new_cycle_stats()` and `print_status()` to match the pattern used by articles/reddit/youtube.

### Fix 3: PDF Sources in Processor — `processor.py`

The processor's `find_raw_sources()` already scans `sources/**/*.md` via `SOURCES_DIR.rglob("*.md")`, which inherently includes `sources/pdfs/`. The real issue was that no PDF markdown files ever existed because Fixes 1-2 were broken.

Added enhancements:
- **Source type breakdown logging** in `run_processor()`: logs counts by type (youtube, reddit, articles, pdfs, other) when raw sources are found
- **Status command breakdown** in `show_status()`: shows remaining raw sources by type so you can see PDF processing status

### Fix 4: Boosted Queries for PDF Searches — `harvester.py`

In the new `pdf_sweep()`, research priority queries from `_system/research-priorities.json` are now applied to PDF searches:
- `get_boosted_queries(priorities)` is called (same function used by YouTube frontier and Reddit search sweeps)
- Each boosted query gets `filetype:pdf` appended
- These are mixed into the search queries alongside the registry-defined queries
- Example: if priority has `"clinical hours for research applicants"`, it becomes `"clinical hours for research applicants filetype:pdf"`

### Fix 5: Google Search Reliability — `pdf_fetcher.py`

**Headers:**
- Changed User-Agent from `"PreMedBrain/1.0"` to a realistic Chrome browser UA string
- Added `Accept-Language` header
- Created separate `PDF_DOWNLOAD_HEADERS` for actual PDF downloads vs. Google search headers
- Added `GOOGLE_SEARCH_DELAY = 5` (separate from the 3s general request delay)

**Retry logic:**
- Added 3-attempt retry loop with exponential backoff
- Handles 429 (rate limit) and 403 (blocked) with 30s * attempt backoff
- Handles general request exceptions with 10s * attempt backoff
- Uses `for/else` pattern to detect exhausted retries

**URL extraction:**
- Primary method: BeautifulSoup parsing (imported inline with ImportError fallback)
  - Extracts Google redirect URLs (`/url?q=ACTUAL_URL&...`) and properly unquotes them
  - Also catches direct PDF href links
- Fallback method: regex patterns (activated if BS4 finds nothing)
  - Two regex patterns: redirect URLs and direct href links
- Replaced the old single regex (`href="(https?://[^"]+\.pdf)"`) which missed Google redirect-wrapped URLs

## Files Modified

1. `/Users/sameerilyas/premed-brain/premed-brain/_system/scripts/pdf_fetcher.py` — Local scanning, improved Google search
2. `/Users/sameerilyas/premed-brain/premed-brain/_system/scripts/harvester.py` — Ollama filter, boosted queries, direct import
3. `/Users/sameerilyas/premed-brain/premed-brain/_system/scripts/processor.py` — Source type breakdown logging

## Files NOT Modified

- `_system/source-registry.json` — No changes needed, PDF sources already configured
- `_system/scripts/yt_utils.py` — No changes needed
- `_system/scripts/article_fetcher.py` — No changes needed (used as reference only)

## Testing

All three modified files pass Python syntax validation (`ast.parse()`). No new dependencies were introduced -- `BeautifulSoup` is already used by `article_fetcher.py` and `harvester.py`, and `pdfplumber`/`PyPDF2` were already conditionally imported in `pdf_fetcher.py`.

## Expected Behavior After Fix

1. **Next harvester cycle**: `pdf_sweep()` will scan the vault, find `MSAR002 - MSAR Premed Course Requirements-1.pdf`, extract its text, save it as `sources/pdfs/local-uploads/msar-premed-course-requirements.md` with `status: "raw"`
2. **Next processor run**: will find the new PDF source file, group it by topic, and synthesize it into knowledge entries via Gemini
3. **Search-based PDFs**: will now go through Ollama filtering before being saved, preventing irrelevant PDFs from cluttering the vault
4. **Priority topics**: any research priorities set via `/voice-dump` or `/sync-context` will generate corresponding PDF search queries
