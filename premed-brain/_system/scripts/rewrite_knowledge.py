#!/usr/bin/env python3
"""
One-time script to rewrite all existing knowledge files into the new factual format.

Reads each knowledge/*.md file, sends to Gemini to extract concrete facts with citations,
strips profile summaries, adds Application Notes, and rewrites in place.

Usage:
    python rewrite_knowledge.py              # Rewrite all knowledge files
    python rewrite_knowledge.py --dry-run    # Show what would be rewritten
    python rewrite_knowledge.py --limit 5    # Process only first N files
"""

import argparse
import json
import logging
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from google import genai
from google.genai import types

# ── Setup ────────────────────────────────────────────────────────────────
sys.path.insert(0, str(Path(__file__).resolve().parent))
from yt_utils import VAULT_ROOT, slugify

ENV_FILE = VAULT_ROOT / "_system" / ".env"
PROFILE_PATH = VAULT_ROOT / "me" / "profile.md"
KNOWLEDGE_DIR = VAULT_ROOT / "knowledge"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("rewriter")

# ── Gemini ───────────────────────────────────────────────────────────────

REWRITE_PROMPT = """You are rewriting a pre-med knowledge file into a pure factual format.

CURRENT FILE CONTENT:
{file_content}

RULES:
1. Extract EVERY concrete fact, data point, statistic, specific piece of advice, deadline, requirement, and actionable information from this file.
2. NEVER mention any specific applicant, student, or person by name. No "Sameer", no "the applicant", no "this student."
3. NEVER give personalized advice like "should focus on..." or "needs to prioritize..."
4. Each fact must be a standalone bullet point.
5. Preserve the source citations — keep all [[wikilink]] citations exactly as they appear.
6. If the file references numbered sources like [1], [2], etc., keep those references.
7. If a fact has no citation at all, add "(uncited)" at the end.
8. Focus on: numbers, percentages, medians, requirements, deadlines, strategies, school-specific data, admissions committee preferences, expert recommendations.
9. Remove all "Confidence", "Relevance to Sameer", "Next step" metadata — just keep the facts.
10. If there are genuinely no extractable facts (only profile summaries), return an empty list.

GOOD output examples:
- "Average matriculant GPA for MD programs: 3.81 [[source-path|Title]]"
- "39% of MCAT test-takers retake the exam, with median improvement of 3 points [[source-path|Title]]"
- "Secondary application costs typically exceed $2,000 for 20+ schools [[source-path|Title]]"

BAD output (NEVER include):
- "Sameer should prioritize maintaining a high GPA..."
- "This is highly relevant to the applicant's profile..."
- "Sameer's current VUMC research..."

Return a JSON object:
{{
  "facts": ["fact 1 with [[citation]]", "fact 2 with [[citation]]", ...],
  "contradictions": ["contradiction description if any"]
}}"""

PROFILE_NOTES = {
    "clinical": "Clinical hours are currently a gap — not yet started. High-priority area for T20-T40 competitiveness.",
    "shadow": "Shadowing not yet started — listed as a gap to address.",
    "mcat": "Current MCAT target: 515+, approximately 2 years out from testing.",
    "research": "Current research: VUMC Neurology Lab (Parkinson's/PPMI neuroimaging). Aiming for poster/publication.",
    "letter": "Letters of recommendation: need to identify writers early. Currently a gap.",
    "recommendation": "Letters of recommendation: need to identify writers early. Currently a gap.",
    "school": "Target: T20-T40 MD programs with health equity alignment and diverse background values.",
    "personal-statement": "Primary narrative: health equity + technology. Secondary: harm reduction, multicultural identity, computational medicine.",
    "essay": "Primary narrative: health equity + technology. Secondary: harm reduction, multicultural identity, computational medicine.",
    "extracurricular": "Key ECs: SaveSpots NFP (harm reduction/Narcan), End No Sleep (sleep health tech), VUMC Neurology Lab.",
    "timeline": "Targeting 2028 application cycle, ~2 years out. Gap year being explored.",
    "gpa": "GPA TBD — tracking as semesters close. Vanderbilt pre-med coursework.",
    "admissions": "Target: T20-T40 MD programs. Profile: research + nonprofit leadership + multicultural background.",
}


def load_api_key() -> str:
    for line in ENV_FILE.read_text().splitlines():
        if line.strip().startswith("GEMINI_API_KEY="):
            return line.strip().split("=", 1)[1].strip()
    sys.exit("GEMINI_API_KEY not found")


def get_application_note(topic: str) -> str:
    """Get the most relevant application note for a topic."""
    topic_lower = topic.lower().replace("-", " ").replace("_", " ")
    for keyword, note in PROFILE_NOTES.items():
        if keyword in topic_lower:
            return note
    return "Target: T20-T40 MD programs. Compare these facts against that benchmark."


def parse_frontmatter(text: str) -> tuple[dict, str]:
    """Parse YAML frontmatter and body."""
    if not text.startswith("---"):
        return {}, text
    end = text.find("---", 3)
    if end == -1:
        return {}, text
    fm_text = text[3:end].strip()
    body = text[end + 3:].strip()
    meta = {}
    for line in fm_text.split("\n"):
        if ":" not in line:
            continue
        key, _, val = line.partition(":")
        meta[key.strip()] = val.strip().strip('"').strip("'")
    return meta, body


def extract_sources_section(body: str) -> str:
    """Extract the Sources section from the body to preserve in output."""
    lines = body.split("\n")
    in_sources = False
    sources = []
    for line in lines:
        if line.strip().startswith("## Sources"):
            in_sources = True
            continue
        elif line.strip().startswith("## ") and in_sources:
            break
        elif in_sources:
            if line.strip():
                sources.append(line)
    return "\n".join(sources)


def rewrite_file(filepath: Path, client: genai.Client, dry_run: bool = False) -> bool:
    """Rewrite a single knowledge file."""
    text = filepath.read_text()
    if len(text.strip()) < 50:
        return False

    meta, body = parse_frontmatter(text)
    topic = meta.get("topic", filepath.parent.name)
    sources_section = extract_sources_section(body)

    if dry_run:
        log.info("  Would rewrite: %s (%d chars)", filepath.name, len(text))
        return True

    # Call Gemini
    prompt = REWRITE_PROMPT.format(file_content=text[:6000])  # Cap at 6k chars

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash-lite",
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.1,
                max_output_tokens=4096,
            ),
        )
        raw = response.text
        json_start = raw.find("{")
        json_end = raw.rfind("}") + 1
        if json_start == -1 or json_end == 0:
            log.warning("  No JSON in response for %s", filepath.name)
            return False
        result = json.loads(raw[json_start:json_end])
    except (json.JSONDecodeError, Exception) as e:
        log.error("  Failed for %s: %s", filepath.name, e)
        return False

    facts = result.get("facts", [])
    if not facts:
        log.warning("  No facts extracted from %s — skipping rewrite", filepath.name)
        return False

    # Filter out any facts that still reference the profile or are too vague
    PROFILE_LEAKS = [
        "sameer", "the applicant", "applicant's", "applicant should",
        "vanderbilt pre-med", "vumc neurology", "savespots", "end no sleep",
        "medicine, health & society", "harm reduction nonprofit",
        "target mcat score: 515", "mcat target timeframe",
        "pakistani background", "chicago area",
    ]
    clean_facts = []
    for f in facts:
        f_lower = f.lower()
        # Skip profile leaks
        if any(leak in f_lower for leak in PROFILE_LEAKS):
            continue
        # Skip facts that are just restating a source title with no real data
        if f_lower.startswith("there are ") and ("explained" in f_lower or "associated with" in f_lower):
            continue
        if "is available" in f_lower and len(f) < 100:
            continue
        if "is a relevant topic" in f_lower:
            continue
        clean_facts.append(f)

    if not clean_facts:
        log.warning("  All facts were profile-based for %s — skipping", filepath.name)
        return False

    # Build new file
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    lines = [
        "---",
        f'topic: "{topic}"',
        f"date_synthesized: {meta.get('date_synthesized', now)}",
        f"date_reformatted: {now}",
        f"sources_count: {meta.get('sources_count', '?')}",
        f"facts_count: {len(clean_facts)}",
        'status: "synthesized"',
        "---",
        "",
        f"# {topic.title().replace('-', ' ').replace('_', ' ')} — Facts",
        "",
    ]

    if sources_section:
        lines.append("## Sources")
        lines.append("")
        lines.append(sources_section)
        lines.append("")

    lines.append("## Facts")
    lines.append("")
    for fact in clean_facts:
        lines.append(f"- {fact}")
    lines.append("")

    contradictions = result.get("contradictions", [])
    if contradictions:
        lines.append("## Contradictions")
        lines.append("")
        for c in contradictions:
            if isinstance(c, str):
                lines.append(f"- {c}")
            else:
                lines.append(f"- {json.dumps(c)}")
        lines.append("")

    # Application Notes
    app_note = get_application_note(topic)
    lines.append("## Application Notes")
    lines.append("")
    lines.append(app_note)
    lines.append("")

    filepath.write_text("\n".join(lines))
    return True


def main():
    parser = argparse.ArgumentParser(description="Rewrite knowledge files to factual format")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--limit", type=int, default=0, help="Max files to process (0=all)")
    args = parser.parse_args()

    log.info("═" * 60)
    log.info("KNOWLEDGE REWRITER — Converting to factual format")
    log.info("═" * 60)

    # Collect all knowledge files (exclude READMEs)
    all_files = sorted(
        f for f in KNOWLEDGE_DIR.rglob("*.md")
        if f.name != "README.md"
    )
    log.info("Found %d knowledge files to rewrite", len(all_files))

    if args.limit > 0:
        all_files = all_files[:args.limit]
        log.info("Limited to %d files", args.limit)

    if not args.dry_run:
        api_key = load_api_key()
        client = genai.Client(api_key=api_key)
    else:
        client = None

    success = 0
    failed = 0
    skipped = 0

    for i, filepath in enumerate(all_files, 1):
        rel = filepath.relative_to(VAULT_ROOT)
        log.info("[%d/%d] %s", i, len(all_files), rel)

        try:
            if rewrite_file(filepath, client, args.dry_run):
                success += 1
            else:
                skipped += 1
        except Exception as e:
            log.error("  Error: %s", e)
            failed += 1

        # Rate limit: ~15 requests/min for free tier
        if not args.dry_run and i % 10 == 0:
            log.info("  Rate limit pause (2s)...")
            time.sleep(2)

    log.info("")
    log.info("═" * 60)
    log.info("REWRITE COMPLETE")
    log.info("  Rewritten: %d", success)
    log.info("  Skipped:   %d", skipped)
    log.info("  Failed:    %d", failed)
    log.info("═" * 60)


if __name__ == "__main__":
    main()
