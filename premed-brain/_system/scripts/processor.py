#!/usr/bin/env python3
"""
Processor — Synthesizes raw source files into structured knowledge using Gemini 2.0 Flash.

Reads all sources with status: raw, groups by topic, sends batches to Gemini for synthesis,
saves knowledge entries, updates school profiles, flags contradictions, and updates dashboards.

Usage:
    python processor.py              # Run a full processing sweep
    python processor.py --dry-run    # Show what would be processed without calling Gemini
    python processor.py --status     # Print processing stats
"""

import argparse
import json
import logging
import os
import re
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path

from google import genai
from google.genai import types

# ── Shared utilities ────────────────────────────────────────────────────────
sys.path.insert(0, str(Path(__file__).resolve().parent))
from yt_utils import VAULT_ROOT, slugify

# ── Paths ───────────────────────────────────────────────────────────────────
ENV_FILE = VAULT_ROOT / "_system" / ".env"
PROFILE_PATH = VAULT_ROOT / "me" / "profile.md"
CONFLICTS_FILE = VAULT_ROOT / "_system" / "conflicts.json"
LOG_FILE = VAULT_ROOT / "_system" / "processor-log.tsv"
DAILY_BRIEF = VAULT_ROOT / "dashboards" / "daily-brief.md"
SOURCES_DIR = VAULT_ROOT / "sources"
KNOWLEDGE_DIR = VAULT_ROOT / "knowledge"
SCHOOL_PROFILES_DIR = KNOWLEDGE_DIR / "school-profiles"

# ── Logging ─────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("processor")

# ── T40 Medical Schools ─────────────────────────────────────────────────────
# Used to detect school mentions and create/update profiles
T40_SCHOOLS = [
    "Harvard", "Johns Hopkins", "Stanford", "UCSF", "Columbia", "Penn",
    "UCLA", "Duke", "Yale", "NYU", "Washington University", "WashU",
    "Vanderbilt", "Northwestern", "Mayo Clinic", "Icahn Mount Sinai",
    "Mount Sinai", "Weill Cornell", "Cornell", "Emory", "Michigan",
    "University of Michigan", "Baylor", "UChicago", "Pritzker",
    "University of Chicago", "Case Western", "UVA", "University of Virginia",
    "Pitt", "University of Pittsburgh", "Brown", "Alpert",
    "USC", "Keck", "Georgetown", "Dartmouth", "Geisel",
    "UNC", "University of North Carolina", "Ohio State",
    "Albert Einstein", "Einstein", "Boston University",
    "Oregon Health", "OHSU", "Sinai", "Rochester",
    "University of Rochester", "Wake Forest", "Tufts",
    "Thomas Jefferson", "Jefferson", "Indiana University",
    "University of Colorado", "Colorado", "University of Iowa", "Iowa",
    "University of Wisconsin", "Wisconsin", "MUSC",
    "University of Maryland", "Maryland",
]

# Normalize lookup: lowercase -> canonical name
T40_CANONICAL = {
    "harvard": "Harvard Medical School",
    "johns hopkins": "Johns Hopkins School of Medicine",
    "stanford": "Stanford School of Medicine",
    "ucsf": "UCSF School of Medicine",
    "columbia": "Columbia Vagelos College of P&S",
    "penn": "Perelman School of Medicine (Penn)",
    "ucla": "David Geffen School of Medicine (UCLA)",
    "duke": "Duke School of Medicine",
    "yale": "Yale School of Medicine",
    "nyu": "NYU Grossman School of Medicine",
    "washington university": "Washington University School of Medicine",
    "washu": "Washington University School of Medicine",
    "vanderbilt": "Vanderbilt School of Medicine",
    "northwestern": "Northwestern Feinberg School of Medicine",
    "mayo clinic": "Mayo Clinic Alix School of Medicine",
    "mount sinai": "Icahn School of Medicine at Mount Sinai",
    "icahn mount sinai": "Icahn School of Medicine at Mount Sinai",
    "sinai": "Icahn School of Medicine at Mount Sinai",
    "weill cornell": "Weill Cornell Medicine",
    "cornell": "Weill Cornell Medicine",
    "emory": "Emory School of Medicine",
    "michigan": "University of Michigan Medical School",
    "university of michigan": "University of Michigan Medical School",
    "baylor": "Baylor College of Medicine",
    "uchicago": "University of Chicago Pritzker School of Medicine",
    "pritzker": "University of Chicago Pritzker School of Medicine",
    "university of chicago": "University of Chicago Pritzker School of Medicine",
    "case western": "Case Western Reserve School of Medicine",
    "uva": "University of Virginia School of Medicine",
    "university of virginia": "University of Virginia School of Medicine",
    "pitt": "University of Pittsburgh School of Medicine",
    "university of pittsburgh": "University of Pittsburgh School of Medicine",
    "brown": "Brown Alpert Medical School",
    "alpert": "Brown Alpert Medical School",
    "usc": "USC Keck School of Medicine",
    "keck": "USC Keck School of Medicine",
    "georgetown": "Georgetown School of Medicine",
    "dartmouth": "Dartmouth Geisel School of Medicine",
    "geisel": "Dartmouth Geisel School of Medicine",
    "unc": "UNC School of Medicine",
    "university of north carolina": "UNC School of Medicine",
    "ohio state": "Ohio State College of Medicine",
    "albert einstein": "Albert Einstein College of Medicine",
    "einstein": "Albert Einstein College of Medicine",
    "boston university": "Boston University Chobanian & Avedisian School of Medicine",
    "ohsu": "Oregon Health & Science University School of Medicine",
    "oregon health": "Oregon Health & Science University School of Medicine",
    "rochester": "University of Rochester School of Medicine",
    "university of rochester": "University of Rochester School of Medicine",
    "wake forest": "Wake Forest School of Medicine",
    "tufts": "Tufts University School of Medicine",
    "thomas jefferson": "Sidney Kimmel Medical College (Jefferson)",
    "jefferson": "Sidney Kimmel Medical College (Jefferson)",
    "indiana university": "Indiana University School of Medicine",
    "university of colorado": "University of Colorado School of Medicine",
    "colorado": "University of Colorado School of Medicine",
    "university of iowa": "University of Iowa Carver College of Medicine",
    "iowa": "University of Iowa Carver College of Medicine",
    "university of wisconsin": "University of Wisconsin School of Medicine",
    "wisconsin": "University of Wisconsin School of Medicine",
    "musc": "Medical University of South Carolina",
    "university of maryland": "University of Maryland School of Medicine",
    "maryland": "University of Maryland School of Medicine",
}


# ═══════════════════════════════════════════════════════════════════════════
# SETUP
# ═══════════════════════════════════════════════════════════════════════════

def load_api_key() -> str:
    """Load GEMINI_API_KEY from _system/.env."""
    if not ENV_FILE.exists():
        log.error("Missing %s — cannot proceed without Gemini API key.", ENV_FILE)
        sys.exit(1)

    for line in ENV_FILE.read_text().splitlines():
        line = line.strip()
        if line.startswith("GEMINI_API_KEY="):
            return line.split("=", 1)[1].strip()

    log.error("GEMINI_API_KEY not found in %s", ENV_FILE)
    sys.exit(1)


def load_profile() -> str:
    """Load me/profile.md content."""
    if PROFILE_PATH.exists():
        return PROFILE_PATH.read_text()
    return ""


def init_gemini(api_key: str) -> genai.Client:
    """Create and return a Gemini client."""
    return genai.Client(api_key=api_key)


# ═══════════════════════════════════════════════════════════════════════════
# SOURCE FILE PARSING
# ═══════════════════════════════════════════════════════════════════════════

def parse_frontmatter(filepath: Path) -> tuple[dict, str]:
    """Parse YAML frontmatter and body from a markdown file. Returns (metadata, body)."""
    text = filepath.read_text()
    if not text.startswith("---"):
        return {}, text

    end = text.find("---", 3)
    if end == -1:
        return {}, text

    fm_text = text[3:end].strip()
    body = text[end + 3:].strip()

    # Simple YAML-like parser (avoids pyyaml dependency)
    meta = {}
    for line in fm_text.split("\n"):
        if ":" not in line:
            continue
        key, _, val = line.partition(":")
        key = key.strip()
        val = val.strip()

        # Strip quotes
        if val.startswith('"') and val.endswith('"'):
            val = val[1:-1]
        elif val.startswith("'") and val.endswith("'"):
            val = val[1:-1]

        # Parse JSON arrays/objects
        if val.startswith("[") or val.startswith("{"):
            try:
                val = json.loads(val)
            except json.JSONDecodeError:
                pass

        # Parse numbers
        if isinstance(val, str):
            try:
                if "." in val:
                    val = float(val)
                else:
                    val = int(val)
            except ValueError:
                pass

        meta[key] = val

    return meta, body


def find_raw_sources() -> list[dict]:
    """Find all source files with status: raw in frontmatter."""
    raw_sources = []

    for md_file in SOURCES_DIR.rglob("*.md"):
        try:
            meta, body = parse_frontmatter(md_file)
            status = str(meta.get("status", "")).strip().lower()
            if status == "raw":
                raw_sources.append({
                    "path": md_file,
                    "meta": meta,
                    "body": body,
                    "relative": str(md_file.relative_to(VAULT_ROOT)),
                })
        except Exception as e:
            log.warning("Failed to parse %s: %s", md_file, e)

    return raw_sources


def group_by_topic(sources: list[dict]) -> dict[str, list[dict]]:
    """Group source files by their frontmatter topics. Each source appears in all its topic groups."""
    groups = {}
    for src in sources:
        topics = src["meta"].get("topics", [])
        if isinstance(topics, str):
            topics = [topics]
        if not topics:
            topics = ["uncategorized"]

        for topic in topics:
            topic = topic.strip().lower()
            if topic not in groups:
                groups[topic] = []
            groups[topic].append(src)

    return groups


# ═══════════════════════════════════════════════════════════════════════════
# GEMINI SYNTHESIS
# ═══════════════════════════════════════════════════════════════════════════

SYNTHESIS_PROMPT = """You are a factual knowledge extractor for a pre-med research database. Your job is to extract CONCRETE FACTS from sources — not to summarize an applicant or give advice.

CRITICAL RULES:
1. Extract ALL concrete facts, data points, statistics, specific advice, deadlines, requirements, and actionable information from the sources.
2. Write factual reference entries, NOT applicant summaries. NEVER reference "the applicant", "Sameer", or any specific person.
3. Every fact MUST cite its source number in [N] format.
4. Each fact should be a discrete, standalone bullet — one fact per bullet.
5. Focus on: numbers, percentages, medians, requirements, deadlines, strategies, school-specific data, admissions committee preferences, and expert recommendations.

GOOD examples:
- "Average matriculant GPA for MD programs: 3.81 [12]"
- "39% of MCAT test-takers retake the exam, with median improvement of 3 points [1]"
- "Secondary application costs typically exceed $2,000 for 20+ schools [14]"
- "Northwestern Feinberg median MCAT: 521, median GPA: 3.94 [3]"

BAD examples (NEVER write these):
- "Sameer should prioritize maintaining a high GPA..." ← applicant advice, not a fact
- "This is highly relevant to the applicant's profile..." ← profile commentary
- "Given Sameer's research at VUMC..." ← profile restating

Also extract:
- If any medical school is specifically discussed, extract: school name and all concrete data points (stats, programs, culture, strengths)
- If sources CONTRADICT each other on any point, flag the conflicting claims

Respond in this JSON format:
{{
  "facts": [
    {{
      "fact": "Concrete factual statement with data [N]",
      "sources": [1, 2],
      "category": "admissions|mcat|clinical|research|schools|timeline|extracurriculars|letters|essays|general"
    }}
  ],
  "school_mentions": [
    {{
      "school_name": "...",
      "data_points": ["Concrete stat or fact [N]", "Another fact [N]"]
    }}
  ],
  "contradictions": [
    {{
      "claim_a": "...",
      "source_a": 1,
      "claim_b": "...",
      "source_b": 3,
      "topic": "..."
    }}
  ]
}}

SOURCES:
{sources_block}"""


def build_source_block(batch: list[dict]) -> str:
    """Build the numbered source text block for the Gemini prompt."""
    blocks = []
    for i, src in enumerate(batch, 1):
        title = src["meta"].get("title", "Untitled")
        source_type = src["meta"].get("source", src["meta"].get("channel", src["meta"].get("subreddit", "Unknown")))
        url = src["meta"].get("url", "")
        summary = src["meta"].get("summary", "")
        # Truncate body to keep within token limits
        body_preview = src["body"][:3000] if src["body"] else ""

        blocks.append(
            f"[SOURCE {i}] {title}\n"
            f"  From: {source_type}\n"
            f"  URL: {url}\n"
            f"  Summary: {summary}\n"
            f"  Content: {body_preview}\n"
        )

    return "\n---\n".join(blocks)


_gemini_client: genai.Client | None = None


def call_gemini(prompt: str) -> dict | None:
    """Call Gemini 2.0 Flash and parse JSON response."""
    global _gemini_client
    if _gemini_client is None:
        log.error("Gemini client not initialized")
        return None

    try:
        response = _gemini_client.models.generate_content(
            model="gemini-2.5-flash-lite",
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.2,
                max_output_tokens=4096,
            ),
        )

        raw = response.text
        # Extract JSON from response
        json_start = raw.find("{")
        json_end = raw.rfind("}") + 1
        if json_start == -1 or json_end == 0:
            log.warning("Gemini response has no JSON block")
            log.debug("Raw response: %s", raw[:500])
            return None

        return json.loads(raw[json_start:json_end])

    except json.JSONDecodeError as e:
        log.error("Failed to parse Gemini JSON: %s", e)
        return None
    except Exception as e:
        log.error("Gemini API error: %s", e)
        return None


def synthesize_batch(topic: str, batch: list[dict], profile: str) -> dict | None:
    """Send a batch of sources to Gemini for synthesis."""
    sources_block = build_source_block(batch)
    prompt = SYNTHESIS_PROMPT.format(sources_block=sources_block)

    log.info("  Calling Gemini for topic '%s' (%d sources, ~%d chars)...",
             topic, len(batch), len(prompt))

    result = call_gemini(prompt)
    if result:
        n_insights = len(result.get("insights", []))
        n_schools = len(result.get("school_mentions", []))
        n_conflicts = len(result.get("contradictions", []))
        log.info("  Got %d insights, %d school mentions, %d contradictions",
                 n_insights, n_schools, n_conflicts)
    return result


# ═══════════════════════════════════════════════════════════════════════════
# KNOWLEDGE OUTPUT
# ═══════════════════════════════════════════════════════════════════════════

def load_existing_facts(topic_dir: Path) -> set[str]:
    """Load existing facts from all files in a topic directory for dedup."""
    existing = set()
    if not topic_dir.exists():
        return existing
    for f in topic_dir.glob("*.md"):
        if f.name == "README.md":
            continue
        text = f.read_text()
        for line in text.split("\n"):
            line = line.strip()
            if line.startswith("- ") and len(line) > 20:
                # Normalize: strip source refs and whitespace for comparison
                normalized = re.sub(r"\[\[.*?\]\]", "", line).strip().lower()
                normalized = re.sub(r"\[?\d+\]?", "", normalized).strip(" -•")
                if len(normalized) > 15:
                    existing.add(normalized)
    return existing


def fact_is_duplicate(fact_text: str, existing_facts: set[str]) -> bool:
    """Check if a fact already exists (fuzzy dedup)."""
    normalized = re.sub(r"\[\[.*?\]\]", "", fact_text).strip().lower()
    normalized = re.sub(r"\[?\d+\]?", "", normalized).strip(" -•")
    if len(normalized) <= 15:
        return False
    return normalized in existing_facts


def build_application_notes(topic: str, facts: list[dict], profile: str) -> str:
    """Build 1-2 sentence Application Notes connecting facts to profile."""
    if not profile:
        return ""
    # Extract key profile data for quick reference
    profile_lower = profile.lower()

    notes = []
    # Check for clinical hours gap
    if "clinical" in topic.lower():
        if "clinical hours" in profile_lower and ("not yet started" in profile_lower or "need to build" in profile_lower):
            notes.append("Clinical hours are currently a gap in the profile — not yet started. This is a high-priority area.")

    # Check for MCAT
    if "mcat" in topic.lower():
        if "515+" in profile or "515" in profile:
            notes.append("Current MCAT target: 515+, approximately 2 years out from testing.")

    # Check for research alignment
    if "research" in topic.lower():
        if "vumc" in profile_lower:
            notes.append("Current research: VUMC Neurology Lab (Parkinson's/PPMI neuroimaging). Aiming for poster/publication.")

    # Check for shadowing gap
    if "shadow" in topic.lower() or "clinical" in topic.lower():
        if "shadowing" in profile_lower and "need to start" in profile_lower:
            notes.append("Shadowing not yet started — listed as a gap to address.")

    # Check for letters gap
    if "letter" in topic.lower() or "recommendation" in topic.lower():
        if "identify letter writers early" in profile_lower:
            notes.append("Letters of recommendation: need to identify writers early. Currently a gap.")

    if not notes:
        # Generic note based on school tier
        if "t20" in profile_lower or "t40" in profile_lower:
            notes.append(f"Target: T20-T40 MD programs. Compare these facts against that benchmark.")

    return " ".join(notes[:2])  # Max 2 sentences


def save_knowledge_entry(topic: str, result: dict, batch: list[dict]) -> Path:
    """Save synthesized knowledge to knowledge/{topic}/ as factual bullets with citations."""
    topic_slug = slugify(topic)
    topic_dir = KNOWLEDGE_DIR / topic_slug
    topic_dir.mkdir(parents=True, exist_ok=True)

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    filename = f"{topic_slug}-{timestamp}.md"
    filepath = topic_dir / filename

    # Build source index: number -> wikilink
    source_wikilinks = {}
    for i, src in enumerate(batch, 1):
        rel = src["relative"]
        title = src["meta"].get("title", "Untitled")
        wiki_path = rel.replace(".md", "")
        source_wikilinks[i] = f"[[{wiki_path}|{title}]]"

    # Load existing facts for dedup
    existing_facts = load_existing_facts(topic_dir)

    # Process facts from Gemini response
    facts = result.get("facts", [])
    # Fallback: if old format with "insights" key, skip gracefully
    if not facts and result.get("insights"):
        facts = [{"fact": ins.get("insight", ""), "sources": ins.get("supporting_sources", []), "category": "general"}
                 for ins in result["insights"]]

    # Replace [N] source refs with actual wikilinks and dedup
    final_facts = []
    for f in facts:
        fact_text = f.get("fact", "").strip()
        if not fact_text:
            continue

        # Check for duplicate
        if fact_is_duplicate(fact_text, existing_facts):
            continue

        # Replace [N] references with wikilinks
        for src_num, wikilink in source_wikilinks.items():
            fact_text = fact_text.replace(f"[{src_num}]", wikilink)

        final_facts.append(fact_text)
        # Add to existing set so we don't duplicate within this batch either
        normalized = re.sub(r"\[\[.*?\]\]", "", fact_text).strip().lower()
        normalized = re.sub(r"\[?\d+\]?", "", normalized).strip(" -•")
        if len(normalized) > 15:
            existing_facts.add(normalized)

    if not final_facts:
        log.info("  No new facts after dedup for topic '%s', skipping file creation", topic)
        return None

    # Build source list
    source_links = [f"{i}. {wl}" for i, wl in sorted(source_wikilinks.items())]

    lines = [
        "---",
        f'topic: "{topic}"',
        f"date_synthesized: {now}",
        f"sources_count: {len(batch)}",
        f"facts_count: {len(final_facts)}",
        'status: "synthesized"',
        "---",
        "",
        f"# {topic.title()} — Facts",
        "",
        "## Sources",
        "",
    ]
    lines.extend(source_links)
    lines.append("")
    lines.append("## Facts")
    lines.append("")
    for fact in final_facts:
        lines.append(f"- {fact}")
    lines.append("")

    # Contradictions section
    contradictions = result.get("contradictions", [])
    if contradictions:
        lines.append("## Contradictions")
        lines.append("")
        for c in contradictions:
            src_a = source_wikilinks.get(c.get("source_a", 0), f"[{c.get('source_a', '?')}]")
            src_b = source_wikilinks.get(c.get("source_b", 0), f"[{c.get('source_b', '?')}]")
            lines.append(f"- **{c.get('topic', 'Unknown')}:** {src_a} says \"{c.get('claim_a', '?')}\" vs {src_b} says \"{c.get('claim_b', '?')}\"")
        lines.append("")

    # Application Notes — short connection to profile
    profile = load_profile()
    app_notes = build_application_notes(topic, facts, profile)
    if app_notes:
        lines.append("## Application Notes")
        lines.append("")
        lines.append(app_notes)
        lines.append("")

    filepath.write_text("\n".join(lines))
    return filepath


def update_school_profile(school: dict, source_batch: list[dict]):
    """Create or update knowledge/school-profiles/{school}.md."""
    school_name = school.get("school_name", "")
    if not school_name:
        return None

    # Try to resolve to canonical name
    canonical = None
    name_lower = school_name.lower()
    for key, canon in T40_CANONICAL.items():
        if key in name_lower or name_lower in key:
            canonical = canon
            break
    if not canonical:
        canonical = school_name

    SCHOOL_PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    slug = slugify(canonical)
    filepath = SCHOOL_PROFILES_DIR / f"{slug}.md"

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    fit_score = school.get("fit_score", "?")
    fit_rationale = school.get("fit_rationale", "")
    data_points = school.get("data_points", [])

    if filepath.exists():
        # Append new data points to existing profile
        existing = filepath.read_text()

        new_section = [
            "",
            f"## Update — {now}",
            "",
            f"**Fit score:** {fit_score}/10",
        ]
        if fit_rationale:
            new_section.append(f"**Rationale:** {fit_rationale}")
        new_section.append("")
        if data_points:
            for dp in data_points:
                new_section.append(f"- {dp}")
            new_section.append("")

        # Add source wikilinks
        new_section.append("**Sources:**")
        for src in source_batch:
            wiki_path = src["relative"].replace(".md", "")
            title = src["meta"].get("title", "Untitled")
            new_section.append(f"- [[{wiki_path}|{title}]]")
        new_section.append("")

        filepath.write_text(existing + "\n".join(new_section))
    else:
        # Create new profile
        lines = [
            "---",
            f'school: "{canonical}"',
            f"fit_score: {fit_score}",
            f"last_updated: {now}",
            'status: "active"',
            "---",
            "",
            f"# {canonical}",
            "",
            f"**Fit score:** {fit_score}/10",
        ]
        if fit_rationale:
            lines.append(f"**Rationale:** {fit_rationale}")
        lines.append("")

        if data_points:
            lines.append("## Key Data Points")
            lines.append("")
            for dp in data_points:
                lines.append(f"- {dp}")
            lines.append("")

        lines.append("## Sources")
        lines.append("")
        for src in source_batch:
            wiki_path = src["relative"].replace(".md", "")
            title = src["meta"].get("title", "Untitled")
            lines.append(f"- [[{wiki_path}|{title}]]")
        lines.append("")

        filepath.write_text("\n".join(lines))

    return filepath


# ═══════════════════════════════════════════════════════════════════════════
# CONFLICTS
# ═══════════════════════════════════════════════════════════════════════════

def append_conflicts(contradictions: list[dict], topic: str, batch: list[dict]):
    """Append contradictions to _system/conflicts.json."""
    if not contradictions:
        return

    existing = []
    if CONFLICTS_FILE.exists():
        try:
            existing = json.loads(CONFLICTS_FILE.read_text())
        except (json.JSONDecodeError, ValueError):
            existing = []

    now = datetime.now(timezone.utc).isoformat()
    for c in contradictions:
        src_a_idx = c.get("source_a", 1) - 1
        src_b_idx = c.get("source_b", 1) - 1
        entry = {
            "date": now,
            "topic": c.get("topic", topic),
            "claim_a": c.get("claim_a", ""),
            "claim_b": c.get("claim_b", ""),
            "source_a": batch[src_a_idx]["relative"] if 0 <= src_a_idx < len(batch) else "unknown",
            "source_b": batch[src_b_idx]["relative"] if 0 <= src_b_idx < len(batch) else "unknown",
            "resolved": False,
        }
        existing.append(entry)

    CONFLICTS_FILE.write_text(json.dumps(existing, indent=2))


# ═══════════════════════════════════════════════════════════════════════════
# FRONTMATTER UPDATE
# ═══════════════════════════════════════════════════════════════════════════

def mark_processed(filepath: Path):
    """Update a source file's frontmatter status from raw to processed."""
    text = filepath.read_text()

    # Handle both quoted and unquoted variants
    updated = text.replace('status: "raw"', 'status: "processed"', 1)
    if updated == text:
        updated = text.replace("status: raw", "status: processed", 1)

    if updated != text:
        filepath.write_text(updated)


# ═══════════════════════════════════════════════════════════════════════════
# DAILY BRIEF
# ═══════════════════════════════════════════════════════════════════════════

def update_daily_brief(all_results: list[dict], total_sources: int, total_insights: int,
                       schools_updated: list[str], contradictions_found: int):
    """Overwrite dashboards/daily-brief.md with today's key findings."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    now_full = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    lines = [
        "---",
        "type: daily-brief",
        f"last_updated: {now_full}",
        "---",
        "",
        "# Daily Research Brief",
        "",
        f"*Last updated: {now_full}*",
        "",
        f"**Sources processed:** {total_sources}",
        f"**Knowledge entries created:** {len(all_results)}",
        f"**Total insights:** {total_insights}",
        f"**Schools updated:** {len(schools_updated)}",
        f"**Contradictions found:** {contradictions_found}",
        "",
    ]

    # Top facts by topic
    all_facts = []
    for entry in all_results:
        topic = entry["topic"]
        for f in entry["result"].get("facts", []):
            all_facts.append((f.get("fact", ""), topic))

    if all_facts:
        lines.append("## Key Facts Extracted")
        lines.append("")
        # Group by topic, show first 3 per topic, max 15 total
        shown = 0
        by_topic = {}
        for fact, topic in all_facts:
            by_topic.setdefault(topic, []).append(fact)
        for topic, facts in sorted(by_topic.items()):
            if shown >= 15:
                break
            lines.append(f"**{topic.title()}:**")
            for fact in facts[:3]:
                lines.append(f"- {fact}")
                shown += 1
            lines.append("")

    if schools_updated:
        lines.append("## Schools Updated")
        lines.append("")
        for school in schools_updated:
            school_slug = slugify(school)
            lines.append(f"- [[knowledge/school-profiles/{school_slug}|{school}]]")
        lines.append("")

    if contradictions_found > 0:
        lines.append(f"## Contradictions")
        lines.append("")
        lines.append(f"{contradictions_found} contradiction(s) flagged. See `_system/conflicts.json` for details.")
        lines.append("")

    # Per-topic summaries
    if all_results:
        lines.append("## Topic Summaries")
        lines.append("")
        for entry in all_results:
            topic = entry["topic"]
            summary = entry["result"].get("topic_summary", "")
            if summary:
                lines.append(f"### {topic.title()}")
                lines.append(f"{summary}")
                lines.append("")

    DAILY_BRIEF.parent.mkdir(parents=True, exist_ok=True)
    DAILY_BRIEF.write_text("\n".join(lines))
    log.info("Updated %s", DAILY_BRIEF.relative_to(VAULT_ROOT))


# ═══════════════════════════════════════════════════════════════════════════
# LOGGING
# ═══════════════════════════════════════════════════════════════════════════

def log_stats(sources_processed: int, knowledge_entries: int,
              schools_updated: int, contradictions_found: int):
    """Append a row to _system/processor-log.tsv."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")

    if not LOG_FILE.exists():
        LOG_FILE.write_text("date\tsources_processed\tknowledge_entries_created\tschools_updated\tcontradictions_found\n")

    with open(LOG_FILE, "a") as f:
        f.write(f"{now}\t{sources_processed}\t{knowledge_entries}\t{schools_updated}\t{contradictions_found}\n")


# ═══════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════

def run_processor(dry_run: bool = False):
    """Main processing sweep."""
    log.info("╔══════════════════════════════════════════════════════════╗")
    log.info("║          PROCESSOR — KNOWLEDGE SYNTHESIS                ║")
    log.info("╚══════════════════════════════════════════════════════════╝")

    # Load API key and profile
    api_key = load_api_key()
    global _gemini_client
    if not dry_run:
        _gemini_client = init_gemini(api_key)
        log.info("Gemini configured (model: gemini-2.5-flash-lite)")

    profile = load_profile()

    # Find raw sources (scans all source types: youtube, reddit, articles, pdfs)
    raw_sources = find_raw_sources()
    log.info("Found %d raw source files", len(raw_sources))

    if not raw_sources:
        log.info("Nothing to process. All sources already handled.")
        return

    # Log source type breakdown
    type_counts = {}
    for src in raw_sources:
        rel = src["relative"]
        if "youtube" in rel:
            stype = "youtube"
        elif "reddit" in rel:
            stype = "reddit"
        elif "articles" in rel:
            stype = "articles"
        elif "pdfs" in rel:
            stype = "pdfs"
        else:
            stype = "other"
        type_counts[stype] = type_counts.get(stype, 0) + 1
    log.info("Source breakdown: %s", ", ".join(f"{k}={v}" for k, v in sorted(type_counts.items())))

    # Group by topic
    topic_groups = group_by_topic(raw_sources)
    log.info("Grouped into %d topics: %s", len(topic_groups), ", ".join(topic_groups.keys()))

    if dry_run:
        log.info("\n── DRY RUN — would process: ──")
        for topic, sources in sorted(topic_groups.items()):
            log.info("  [%s] %d sources", topic, len(sources))
            for src in sources:
                log.info("    - %s", src["relative"])
        log.info("Total source files: %d", len(raw_sources))
        return

    # Process each topic group
    all_results = []           # list of {"topic": ..., "result": ..., "batch": ...}
    all_processed_files = set()  # track which files we've marked processed
    total_insights = 0
    all_schools_updated = []
    total_contradictions = 0

    for topic, sources in sorted(topic_groups.items()):
        # Batch into groups of up to 20
        for batch_start in range(0, len(sources), 20):
            batch = sources[batch_start:batch_start + 20]
            batch_label = f"{topic} (batch {batch_start // 20 + 1})"

            log.info("\n── Processing: %s (%d sources) ──", batch_label, len(batch))

            try:
                result = synthesize_batch(topic, batch, profile)
                if not result:
                    log.error("  Gemini returned no result for %s, skipping batch", batch_label)
                    continue

                # Save knowledge entry
                kpath = save_knowledge_entry(topic, result, batch)
                if kpath is None:
                    # All facts were duplicates, still mark sources processed
                    for src in batch:
                        fpath = src["path"]
                        if str(fpath) not in all_processed_files:
                            mark_processed(fpath)
                            all_processed_files.add(str(fpath))
                    continue
                log.info("  Saved: %s", kpath.relative_to(VAULT_ROOT))

                all_results.append({"topic": topic, "result": result, "batch": batch})
                total_insights += len(result.get("facts", result.get("insights", [])))

                # School profiles
                for school in result.get("school_mentions", []):
                    spath = update_school_profile(school, batch)
                    if spath:
                        school_name = school.get("school_name", "Unknown")
                        log.info("  Updated school profile: %s", school_name)
                        if school_name not in all_schools_updated:
                            all_schools_updated.append(school_name)

                # Contradictions
                contradictions = result.get("contradictions", [])
                if contradictions:
                    append_conflicts(contradictions, topic, batch)
                    total_contradictions += len(contradictions)
                    log.info("  Flagged %d contradiction(s)", len(contradictions))

                # Mark source files as processed
                for src in batch:
                    fpath = src["path"]
                    if str(fpath) not in all_processed_files:
                        mark_processed(fpath)
                        all_processed_files.add(str(fpath))

            except Exception:
                log.error("  Batch failed: %s\n%s", batch_label, traceback.format_exc())
                continue

    # Update daily brief
    update_daily_brief(all_results, len(all_processed_files), total_insights,
                       all_schools_updated, total_contradictions)

    # Log stats
    log_stats(len(all_processed_files), len(all_results),
              len(all_schools_updated), total_contradictions)

    # Final summary
    log.info("\n" + "═" * 60)
    log.info("PROCESSING COMPLETE")
    log.info("  Sources processed:        %d", len(all_processed_files))
    log.info("  Knowledge entries created: %d", len(all_results))
    log.info("  Total insights:           %d", total_insights)
    log.info("  Schools updated:          %d", len(all_schools_updated))
    log.info("  Contradictions found:     %d", total_contradictions)
    log.info("═" * 60)


def show_status():
    """Print processor stats."""
    if not LOG_FILE.exists():
        print("No processor runs yet.")
        return

    lines = LOG_FILE.read_text().strip().split("\n")
    if len(lines) <= 1:
        print("No processor runs yet.")
        return

    print(f"\nProcessor Log ({len(lines) - 1} runs):")
    print(f"  {'Date':<20} {'Sources':<10} {'Knowledge':<12} {'Schools':<10} {'Conflicts':<10}")
    print(f"  {'─'*20} {'─'*10} {'─'*12} {'─'*10} {'─'*10}")
    for line in lines[-6:]:  # last 5 runs
        if line.startswith("date"):
            continue
        parts = line.split("\t")
        if len(parts) >= 5:
            print(f"  {parts[0]:<20} {parts[1]:<10} {parts[2]:<12} {parts[3]:<10} {parts[4]:<10}")

    # Count remaining raw files with type breakdown
    raw = find_raw_sources()
    print(f"\n  Raw sources remaining: {len(raw)}")
    if raw:
        type_counts = {}
        for src in raw:
            rel = src["relative"]
            if "youtube" in rel:
                stype = "youtube"
            elif "reddit" in rel:
                stype = "reddit"
            elif "articles" in rel:
                stype = "articles"
            elif "pdfs" in rel:
                stype = "pdfs"
            else:
                stype = "other"
            type_counts[stype] = type_counts.get(stype, 0) + 1
        print(f"  Breakdown: {', '.join(f'{k}={v}' for k, v in sorted(type_counts.items()))}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="PreMed Knowledge Processor")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be processed without calling Gemini")
    parser.add_argument("--status", action="store_true", help="Show processing stats")
    args = parser.parse_args()

    if args.status:
        show_status()
    elif args.dry_run:
        run_processor(dry_run=True)
    else:
        run_processor()
