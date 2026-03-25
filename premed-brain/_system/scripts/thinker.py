#!/usr/bin/env python3
"""
Thinker — The reasoning layer of PreMed GigaBrain.

Runs as a single sweep (scheduled 2x daily). Resolves curiosity claims,
synthesizes emerging patterns, detects knowledge gaps, checks profile gaps,
and generates a daily brief.

Uses Gemini 2.5 Flash Lite via _system/.env API key.

Usage:
    python thinker.py              # Full sweep
    python thinker.py --dry-run    # Show what would be processed
    python thinker.py --status     # Print stats from log
"""

import argparse
import json
import logging
import os
import re
import sys
import time
import traceback
from datetime import datetime, timezone, timedelta
from pathlib import Path

from google import genai
from google.genai import types

# ── Shared utilities ────────────────────────────────────────────────────────
sys.path.insert(0, str(Path(__file__).resolve().parent))
from yt_utils import VAULT_ROOT, slugify

# ── Paths ───────────────────────────────────────────────────────────────────
ENV_FILE = VAULT_ROOT / "_system" / ".env"
PROFILE_PATH = VAULT_ROOT / "me" / "profile.md"
CURIOSITY_QUEUE = VAULT_ROOT / "_system" / "curiosity-queue.json"
CONFLICTS_FILE = VAULT_ROOT / "_system" / "conflicts.json"
PRIORITIES_FILE = VAULT_ROOT / "_system" / "research-priorities.json"
DAILY_BRIEF = VAULT_ROOT / "dashboards" / "daily-brief.md"
KNOWLEDGE_DIR = VAULT_ROOT / "knowledge"
MYTHS_DIR = KNOWLEDGE_DIR / "myths-and-corrections"
RECOMMENDATIONS_FILE = VAULT_ROOT / "advisor" / "recommendations" / "latest.md"
SESSIONS_DIR = VAULT_ROOT / "advisor" / "sessions"
LOG_FILE = VAULT_ROOT / "_system" / "thinker-log.tsv"

GEMINI_MODEL = "gemini-2.5-flash-lite"
MAX_CLAIMS_PER_RUN = 5

# ── Logging ─────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("thinker")

# ── Gemini client ───────────────────────────────────────────────────────────
_client: genai.Client | None = None


def load_api_key() -> str:
    if not ENV_FILE.exists():
        log.error("Missing %s", ENV_FILE)
        sys.exit(1)
    for line in ENV_FILE.read_text().splitlines():
        if line.strip().startswith("GEMINI_API_KEY="):
            return line.strip().split("=", 1)[1].strip()
    log.error("GEMINI_API_KEY not found in %s", ENV_FILE)
    sys.exit(1)


def init_gemini():
    global _client
    _client = genai.Client(api_key=load_api_key())
    log.info("Gemini configured (model: %s)", GEMINI_MODEL)


def ask_gemini(prompt: str, max_tokens: int = 4096) -> str | None:
    """Send a prompt to Gemini, return raw text response."""
    if _client is None:
        return None
    try:
        resp = _client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.2,
                max_output_tokens=max_tokens,
            ),
        )
        return resp.text
    except Exception as e:
        log.error("Gemini error: %s", e)
        return None


def ask_gemini_json(prompt: str, max_tokens: int = 4096) -> dict | None:
    """Send a prompt to Gemini, parse JSON from response."""
    raw = ask_gemini(prompt, max_tokens)
    if not raw:
        return None
    try:
        start = raw.find("{")
        end = raw.rfind("}") + 1
        if start == -1 or end == 0:
            # Try array
            start = raw.find("[")
            end = raw.rfind("]") + 1
        if start == -1 or end == 0:
            log.warning("No JSON in Gemini response")
            return None
        return json.loads(raw[start:end])
    except json.JSONDecodeError as e:
        log.warning("JSON parse error: %s", e)
        return None


def load_profile() -> str:
    return PROFILE_PATH.read_text() if PROFILE_PATH.exists() else ""


def load_json(path: Path) -> list | dict:
    if not path.exists():
        return [] if "queue" in path.name or "conflicts" in path.name else {}
    try:
        return json.loads(path.read_text())
    except (json.JSONDecodeError, ValueError):
        return [] if "queue" in path.name or "conflicts" in path.name else {}


def save_json(path: Path, data):
    path.write_text(json.dumps(data, indent=2))


# ═══════════════════════════════════════════════════════════════════════════
# STEP 1: CURIOSITY RESOLUTION
# ═══════════════════════════════════════════════════════════════════════════

def find_knowledge_evidence(topic: str) -> str:
    """Search knowledge/ files for text related to a topic. Returns concatenated excerpts."""
    evidence = []
    topic_lower = topic.lower()
    topic_words = set(topic_lower.split())

    for md in KNOWLEDGE_DIR.rglob("*.md"):
        if md.name == "README.md":
            continue
        try:
            text = md.read_text()
            text_lower = text.lower()
            # Check if topic words appear in the file
            matches = sum(1 for w in topic_words if w in text_lower and len(w) > 3)
            if matches >= min(2, len(topic_words)):
                # Extract relevant paragraphs
                for para in text.split("\n\n"):
                    para_lower = para.lower()
                    if any(w in para_lower for w in topic_words if len(w) > 3):
                        evidence.append(f"[{md.relative_to(VAULT_ROOT)}]\n{para[:500]}")
                        if len(evidence) >= 10:
                            break
        except Exception:
            continue
        if len(evidence) >= 10:
            break

    return "\n\n---\n\n".join(evidence) if evidence else "No direct evidence found in knowledge base."


def resolve_curiosity(stats: dict) -> int:
    """Resolve queued claims and unresolved contradictions."""
    log.info("── Step 1: Curiosity Resolution ──")

    resolved = 0

    # Load conflicts
    conflicts = load_json(CONFLICTS_FILE)
    unresolved_conflicts = [c for c in conflicts if not c.get("resolved", False)]

    # Load curiosity queue claims
    queue = load_json(CURIOSITY_QUEUE)
    queued_claims = [c for c in queue.get("claims", []) if not c.get("investigated", False)]

    # Build work items (up to MAX_CLAIMS_PER_RUN)
    work_items = []
    for c in unresolved_conflicts[:MAX_CLAIMS_PER_RUN]:
        work_items.append(("conflict", c))
    remaining = MAX_CLAIMS_PER_RUN - len(work_items)
    for c in queued_claims[:remaining]:
        work_items.append(("claim", c))

    if not work_items:
        log.info("  No claims or conflicts to resolve")
        return 0

    log.info("  Processing %d items (%d conflicts, %d claims)",
             len(work_items),
             sum(1 for t, _ in work_items if t == "conflict"),
             sum(1 for t, _ in work_items if t == "claim"))

    profile = load_profile()

    for item_type, item in work_items:
        try:
            if item_type == "conflict":
                topic = item.get("topic", "Unknown")
                claim_a = item.get("claim_a", "")
                claim_b = item.get("claim_b", "")
                source_a = item.get("source_a", "unknown")
                source_b = item.get("source_b", "unknown")
            else:
                topic = item.get("claim_text", "Unknown claim")
                claim_a = topic
                claim_b = ""
                source_a = "curiosity queue"
                source_b = ""

            log.info("  Resolving: %s", topic[:70])

            # Search knowledge base for evidence
            evidence = find_knowledge_evidence(topic)

            prompt = f"""You are a research fact-checker for a pre-med student's knowledge base.

APPLICANT CONTEXT (for relevance):
{profile[:800]}

ITEM TO RESOLVE:
Topic: {topic}
Claim A: {claim_a}
Source A: {source_a}
{"Claim B: " + claim_b if claim_b else ""}
{"Source B: " + source_b if claim_b else ""}

EVIDENCE FROM KNOWLEDGE BASE:
{evidence[:4000]}

Based on the evidence, determine:
1. Is there a clear answer? Rate as: "verified" (one claim is clearly correct), "debunked" (a claim is clearly wrong), or "inconclusive" (not enough evidence)
2. What is the verdict? Which claim is correct, or why it's inconclusive?
3. What is the practical implication for this specific pre-med applicant?

Respond in JSON:
{{
  "verdict": "verified|debunked|inconclusive",
  "correct_claim": "the claim that is correct, or null if inconclusive",
  "explanation": "2-3 sentence explanation with evidence",
  "practical_note": "1 sentence on what this means for the applicant",
  "confidence": "HIGH|MEDIUM|LOW"
}}"""

            result = ask_gemini_json(prompt)
            if not result:
                continue

            verdict = result.get("verdict", "inconclusive")
            explanation = result.get("explanation", "")
            practical = result.get("practical_note", "")
            log.info("    Verdict: %s — %s", verdict, explanation[:80])

            # Write results
            if verdict == "debunked":
                _write_myth(topic, claim_a, claim_b, result, source_a, source_b)
            elif verdict == "verified":
                _append_to_knowledge(topic, result)

            # Mark as resolved
            if item_type == "conflict":
                item["resolved"] = True
                item["resolution"] = result
            else:
                item["investigated"] = 1
                item["investigation_result"] = json.dumps(result)

            resolved += 1

        except Exception:
            log.error("  Failed to resolve: %s\n%s", topic[:50], traceback.format_exc())

    # Save updated data
    save_json(CONFLICTS_FILE, conflicts)

    claims = queue.get("claims", [])
    for work_type, work_item in work_items:
        if work_type == "claim":
            for c in claims:
                if c.get("claim_text") == work_item.get("claim_text"):
                    c["investigated"] = work_item.get("investigated", 0)
                    c["investigation_result"] = work_item.get("investigation_result", "")
    queue["claims"] = claims
    save_json(CURIOSITY_QUEUE, queue)

    stats["claims_resolved"] = resolved
    return resolved


def _write_myth(topic: str, claim_a: str, claim_b: str, result: dict,
                source_a: str, source_b: str):
    """Write a debunked claim to knowledge/myths-and-corrections/."""
    MYTHS_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    slug = slugify(topic)[:60]
    filepath = MYTHS_DIR / f"{slug}-{now}.md"

    correct = result.get("correct_claim", "")
    explanation = result.get("explanation", "")
    practical = result.get("practical_note", "")

    lines = [
        "---",
        f'topic: "{topic}"',
        f"date_resolved: {now}",
        f'verdict: "debunked"',
        f'confidence: "{result.get("confidence", "MEDIUM")}"',
        "---",
        "",
        f"# Myth: {topic}",
        "",
        f"**Claim A:** {claim_a}",
        f"**Source:** {source_a}",
        "",
    ]
    if claim_b:
        lines.append(f"**Claim B:** {claim_b}")
        lines.append(f"**Source:** {source_b}")
        lines.append("")

    lines.extend([
        f"## Verdict: DEBUNKED",
        "",
        f"**Correct:** {correct}",
        "",
        f"**Evidence:** {explanation}",
        "",
        f"**For Sameer:** {practical}",
        "",
    ])

    filepath.write_text("\n".join(lines))
    log.info("    Wrote myth: %s", filepath.name)


def _append_to_knowledge(topic: str, result: dict):
    """Append a verified fact to the relevant knowledge/ topic file."""
    topic_slug = slugify(topic)[:40]
    topic_dir = KNOWLEDGE_DIR / topic_slug
    if not topic_dir.exists():
        # Try finding a close match
        for d in KNOWLEDGE_DIR.iterdir():
            if d.is_dir() and topic_slug[:15] in d.name:
                topic_dir = d
                break
        else:
            topic_dir.mkdir(parents=True, exist_ok=True)

    # Find most recent file in this dir, or create new
    existing = sorted(topic_dir.glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    entry = (
        f"\n\n## Verified Fact — {now}\n\n"
        f"**{result.get('correct_claim', topic)}**\n\n"
        f"{result.get('explanation', '')}\n\n"
        f"*Practical implication:* {result.get('practical_note', '')}\n"
        f"*Confidence:* {result.get('confidence', 'MEDIUM')}\n"
    )

    if existing and existing[0].name != "README.md":
        with open(existing[0], "a") as f:
            f.write(entry)
        log.info("    Appended to: %s", existing[0].name)
    else:
        filepath = topic_dir / f"{topic_slug}-verified-{now}.md"
        content = f"---\ntopic: \"{topic}\"\ndate: {now}\nstatus: \"verified\"\n---\n\n# {topic}\n{entry}"
        filepath.write_text(content)
        log.info("    Created: %s", filepath.name)


# ═══════════════════════════════════════════════════════════════════════════
# STEP 2: KNOWLEDGE SYNTHESIS
# ═══════════════════════════════════════════════════════════════════════════

SOURCE_CREDIBILITY = {
    "aamc": 10, "msar": 10, "usnews": 8,
    "shemmassian": 8, "med school insiders": 7, "med-school-insiders": 7,
    "youtube": 5, "michael-minh-le": 6, "kevin-jubbal": 6,
    "reddit": 3, "r-premed": 3, "r-mcat": 3,
}


def get_credibility(filepath: Path) -> int:
    """Estimate source credibility from file path."""
    path_str = str(filepath).lower()
    for key, score in SOURCE_CREDIBILITY.items():
        if key in path_str:
            return score
    return 5


def find_recent_knowledge(hours: int = 12) -> list[dict]:
    """Find knowledge/ files updated in the last N hours."""
    cutoff = time.time() - (hours * 3600)
    recent = []
    for md in KNOWLEDGE_DIR.rglob("*.md"):
        if md.name == "README.md":
            continue
        if md.stat().st_mtime >= cutoff:
            try:
                text = md.read_text()
                recent.append({
                    "path": md,
                    "relative": str(md.relative_to(VAULT_ROOT)),
                    "text": text[:3000],
                    "credibility": get_credibility(md),
                })
            except Exception:
                continue
    return recent


def synthesize_patterns(stats: dict) -> list[dict]:
    """Look for emerging patterns across recent knowledge files."""
    log.info("── Step 2: Knowledge Synthesis ──")

    recent = find_recent_knowledge(hours=12)
    if len(recent) < 3:
        log.info("  Only %d recent files — need at least 3 for pattern detection", len(recent))
        return []

    log.info("  Found %d knowledge files updated in last 12 hours", len(recent))

    # Group by parent directory (topic area)
    topic_groups = {}
    for r in recent:
        topic = r["path"].parent.name
        if topic not in topic_groups:
            topic_groups[topic] = []
        topic_groups[topic].append(r)

    # Only synthesize topics with 2+ files
    multi_source_topics = {t: files for t, files in topic_groups.items() if len(files) >= 2}
    if not multi_source_topics:
        log.info("  No topics with multiple recent files")
        return []

    log.info("  Topics with multiple files: %s", list(multi_source_topics.keys()))

    profile = load_profile()
    syntheses = []

    for topic, files in list(multi_source_topics.items())[:5]:  # Max 5 topics
        # Sort by credibility
        files.sort(key=lambda f: f["credibility"], reverse=True)

        sources_text = "\n\n---\n\n".join(
            f"[Source: {f['relative']}, credibility: {f['credibility']}/10]\n{f['text'][:1500]}"
            for f in files[:8]
        )

        prompt = f"""You are synthesizing knowledge for a pre-med student's vault.

TOPIC: {topic}
NUMBER OF SOURCES: {len(files)}
SOURCE CREDIBILITY SCALE: AAMC data (10) > Admissions consultant blog (7-8) > YouTube creator (5-6) > Reddit post (3)

APPLICANT:
{profile[:600]}

SOURCES (ordered by credibility):
{sources_text}

Look for PATTERNS and CONSENSUS across these sources. Build a consensus entry.
Weight higher-credibility sources more heavily.

Respond in JSON:
{{
  "consensus": "Based on {len(files)} sources, the consensus on {topic} is...",
  "confidence": "HIGH|MEDIUM|LOW",
  "key_pattern": "The main pattern emerging across sources",
  "dissenting_views": "Any notable disagreements",
  "relevance_to_applicant": 1-10,
  "actionable_insight": "What should the applicant DO based on this consensus"
}}"""

        result = ask_gemini_json(prompt)
        if result:
            syntheses.append({"topic": topic, "result": result, "source_count": len(files)})
            log.info("  Synthesized: %s (confidence: %s)", topic, result.get("confidence"))

            # Save consensus to knowledge
            _save_consensus(topic, result, files)

    stats["syntheses_created"] = len(syntheses)
    return syntheses


def _save_consensus(topic: str, result: dict, files: list[dict]):
    """Save a consensus entry to the topic's knowledge dir."""
    topic_dir = KNOWLEDGE_DIR / slugify(topic)
    topic_dir.mkdir(parents=True, exist_ok=True)

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    filepath = topic_dir / f"consensus-{now}.md"

    source_links = "\n".join(
        f"- [[{f['relative'].replace('.md', '')}]] (credibility: {f['credibility']}/10)"
        for f in files
    )

    lines = [
        "---",
        f'topic: "{topic}"',
        f"date_synthesized: {now}",
        f'type: "consensus"',
        f'confidence: "{result.get("confidence", "MEDIUM")}"',
        f"sources_count: {len(files)}",
        f'status: "synthesized"',
        "---",
        "",
        f"# Consensus: {topic.replace('-', ' ').title()}",
        "",
        result.get("consensus", ""),
        "",
        f"**Key pattern:** {result.get('key_pattern', '')}",
        "",
        f"**Dissenting views:** {result.get('dissenting_views', 'None noted')}",
        "",
        f"**For Sameer (relevance {result.get('relevance_to_applicant', '?')}/10):** {result.get('actionable_insight', '')}",
        "",
        "## Sources",
        "",
        source_links,
        "",
    ]

    filepath.write_text("\n".join(lines))
    log.info("    Saved consensus: %s", filepath.name)


# ═══════════════════════════════════════════════════════════════════════════
# STEP 3: CONTEXT-AWARE FOCUS
# ═══════════════════════════════════════════════════════════════════════════

def detect_gaps(stats: dict) -> list[str]:
    """Read priorities + recent voice dumps. Find thin coverage areas. Update priorities."""
    log.info("── Step 3: Context-Aware Focus ──")

    priorities = load_json(PRIORITIES_FILE)
    if not isinstance(priorities, dict):
        priorities = {}

    focus_topics = priorities.get("focus_topics", [])
    focus_queries = priorities.get("focus_queries", [])
    recent_concerns = priorities.get("recent_concerns", [])

    # Read recent voice dumps (last 3 days)
    voice_topics = []
    cutoff = datetime.now(timezone.utc) - timedelta(days=3)
    if SESSIONS_DIR.exists():
        for md in SESSIONS_DIR.glob("voice-dump-*.md"):
            try:
                mtime = datetime.fromtimestamp(md.stat().st_mtime, tz=timezone.utc)
                if mtime >= cutoff:
                    text = md.read_text()[:2000]
                    voice_topics.append(text)
            except Exception:
                continue

    # Combine all current focus areas
    all_focus = set(focus_topics + recent_concerns)
    if voice_topics:
        # Extract topics from voice dumps
        combined_voice = "\n".join(voice_topics)
        prompt = f"""Extract the key TOPICS and CONCERNS from these recent session notes.
Return a JSON array of topic strings (max 10):

{combined_voice[:3000]}"""
        extracted = ask_gemini_json(prompt)
        if isinstance(extracted, list):
            all_focus.update(extracted)

    if not all_focus:
        log.info("  No focus topics to check for gaps")
        return []

    log.info("  Checking coverage for %d focus areas: %s", len(all_focus), list(all_focus)[:10])

    # Check coverage: count knowledge files per topic
    gaps = []
    for topic in all_focus:
        topic_slug = slugify(str(topic))
        topic_dir = KNOWLEDGE_DIR / topic_slug
        file_count = len(list(topic_dir.glob("*.md"))) if topic_dir.exists() else 0

        # Also search broadly
        if file_count == 0:
            broad_count = 0
            topic_lower = str(topic).lower()
            for md in KNOWLEDGE_DIR.rglob("*.md"):
                if md.name == "README.md":
                    continue
                try:
                    if topic_lower in md.read_text()[:500].lower():
                        broad_count += 1
                except Exception:
                    continue
                if broad_count >= 3:
                    break
            file_count = broad_count

        if file_count < 2:
            gaps.append(str(topic))
            log.info("  GAP: '%s' has only %d knowledge entries", topic, file_count)

    # Update priorities with auto-detected gaps
    if gaps:
        existing_gaps = priorities.get("auto_detected_gaps", [])
        new_gaps = [g for g in gaps if g not in existing_gaps]
        if new_gaps:
            priorities["auto_detected_gaps"] = list(set(existing_gaps + new_gaps))
            # Also add gap topics to focus_queries so harvester picks them up
            for gap in new_gaps:
                query = f"{gap} pre-med advice"
                if query not in priorities.get("focus_queries", []):
                    priorities.setdefault("focus_queries", []).append(query)

            priorities["last_updated"] = datetime.now(timezone.utc).isoformat()
            save_json(PRIORITIES_FILE, priorities)
            log.info("  Added %d gaps to research priorities", len(new_gaps))

    stats["gaps_detected"] = len(gaps)
    return gaps


# ═══════════════════════════════════════════════════════════════════════════
# STEP 4: PROFILE GAP CHECK
# ═══════════════════════════════════════════════════════════════════════════

def check_profile_gaps(stats: dict) -> dict | None:
    """Compare profile against what knowledge says schools want. Write recommendations."""
    log.info("── Step 4: Profile Gap Check ──")

    profile = load_profile()
    if not profile:
        log.warning("  No profile found")
        return None

    # Gather knowledge about requirements
    requirement_evidence = []
    for search_dir in ["admissions", "admissions-strategy", "gpa-requirements",
                       "mcat-score", "clinical-experience", "research",
                       "letters-of-recommendation", "shadowing", "timeline"]:
        topic_dir = KNOWLEDGE_DIR / search_dir
        if topic_dir.exists():
            for md in sorted(topic_dir.glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)[:2]:
                if md.name == "README.md":
                    continue
                try:
                    requirement_evidence.append(md.read_text()[:1500])
                except Exception:
                    continue

    evidence_text = "\n\n---\n\n".join(requirement_evidence[:10]) if requirement_evidence else "Limited knowledge available."

    prompt = f"""You are an expert pre-med advisor analyzing a student's profile for gaps.

STUDENT PROFILE:
{profile}

WHAT THE KNOWLEDGE BASE SAYS SCHOOLS WANT:
{evidence_text[:8000]}

Analyze the profile against what competitive T20-T40 MD programs typically require.
Compare current stats, experiences, and timeline against known benchmarks.

Respond in JSON:
{{
  "gaps": [
    {{
      "area": "e.g., Clinical Hours",
      "current_status": "what the profile shows",
      "target": "what schools typically want",
      "urgency": "HIGH|MEDIUM|LOW",
      "action": "specific next step"
    }}
  ],
  "strengths": ["list of profile strengths relative to T20-T40 targets"],
  "top_3_recommendations": [
    "Most important thing to do right now",
    "Second priority",
    "Third priority"
  ],
  "overall_readiness": "assessment of where the student stands"
}}"""

    result = ask_gemini_json(prompt)
    if not result:
        log.warning("  Failed to get gap analysis from Gemini")
        return None

    gaps = result.get("gaps", [])
    recs = result.get("top_3_recommendations", [])
    log.info("  Found %d gaps, %d strengths", len(gaps), len(result.get("strengths", [])))

    # Write recommendations
    _write_recommendations(result)

    return result


def _write_recommendations(analysis: dict):
    """Write top 3 recommendations to advisor/recommendations/latest.md."""
    RECOMMENDATIONS_FILE.parent.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    recs = analysis.get("top_3_recommendations", [])
    gaps = analysis.get("gaps", [])
    strengths = analysis.get("strengths", [])
    overall = analysis.get("overall_readiness", "")

    lines = [
        "---",
        f"last_updated: {now}",
        'type: "recommendations"',
        "---",
        "",
        "# Current Recommendations",
        "",
        f"*Generated: {now}*",
        "",
        "## Overall Assessment",
        "",
        overall,
        "",
        "## Top 3 Priorities",
        "",
    ]

    for i, rec in enumerate(recs[:3], 1):
        lines.append(f"{i}. **{rec}**")
    lines.append("")

    if gaps:
        lines.append("## Gap Analysis")
        lines.append("")
        lines.append("| Area | Current | Target | Urgency | Action |")
        lines.append("|------|---------|--------|---------|--------|")
        for g in gaps:
            lines.append(
                f"| {g.get('area', '?')} "
                f"| {g.get('current_status', '?')} "
                f"| {g.get('target', '?')} "
                f"| {g.get('urgency', '?')} "
                f"| {g.get('action', '?')} |"
            )
        lines.append("")

    if strengths:
        lines.append("## Current Strengths")
        lines.append("")
        for s in strengths:
            lines.append(f"- {s}")
        lines.append("")

    RECOMMENDATIONS_FILE.write_text("\n".join(lines))
    log.info("  Updated: %s", RECOMMENDATIONS_FILE.relative_to(VAULT_ROOT))


# ═══════════════════════════════════════════════════════════════════════════
# STEP 5: DAILY BRIEF
# ═══════════════════════════════════════════════════════════════════════════

def generate_daily_brief(claims_resolved: int, syntheses: list[dict],
                         gaps: list[str], profile_analysis: dict | None):
    """Generate dashboards/daily-brief.md — morning briefing style."""
    log.info("── Step 5: Daily Brief ──")

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    priorities = load_json(PRIORITIES_FILE)

    lines = [
        "---",
        "type: daily-brief",
        f"last_updated: {now}",
        "generated_by: thinker",
        "---",
        "",
        "# Daily Brief",
        "",
        f"*Generated: {now} by the Thinker*",
        "",
    ]

    # Priority Actions
    lines.append("## Priority Actions")
    lines.append("")
    if profile_analysis:
        recs = profile_analysis.get("top_3_recommendations", [])
        for i, rec in enumerate(recs[:3], 1):
            lines.append(f"{i}. {rec}")

        high_gaps = [g for g in profile_analysis.get("gaps", []) if g.get("urgency") == "HIGH"]
        if high_gaps:
            lines.append("")
            lines.append("**Urgent gaps:**")
            for g in high_gaps:
                lines.append(f"- {g.get('area', '?')}: {g.get('action', '?')}")
    else:
        lines.append("*Profile analysis unavailable this cycle.*")
    lines.append("")

    # Key Findings Today
    lines.append("## Key Findings Today")
    lines.append("")
    if syntheses:
        for s in syntheses:
            result = s["result"]
            lines.append(f"### {s['topic'].replace('-', ' ').title()}")
            lines.append(f"{result.get('consensus', '')}")
            if result.get("actionable_insight"):
                lines.append(f"- **Action:** {result['actionable_insight']}")
            lines.append("")
    elif claims_resolved > 0:
        lines.append(f"Resolved {claims_resolved} claims/contradictions. See `knowledge/myths-and-corrections/` for debunked claims.")
        lines.append("")
    else:
        lines.append("*No new patterns detected this cycle. The system is monitoring.*")
        lines.append("")

    # Knowledge Gaps
    lines.append("## Knowledge Gaps")
    lines.append("")
    if gaps:
        lines.append("These topics need more coverage — the harvester will boost searches:")
        lines.append("")
        for g in gaps:
            lines.append(f"- {g}")
    else:
        lines.append("*No critical gaps detected. Coverage is adequate across focus areas.*")
    lines.append("")

    # Current Research Focus
    lines.append("## Current Research Focus")
    lines.append("")
    focus = priorities.get("focus_topics", [])
    queries = priorities.get("focus_queries", [])
    schools = priorities.get("focus_schools", [])
    if focus or queries or schools:
        if focus:
            lines.append(f"**Topics:** {', '.join(focus)}")
        if schools:
            lines.append(f"**Schools:** {', '.join(schools)}")
        if queries:
            lines.append(f"**Harvester boosting:** {len(queries)} custom queries")
    else:
        lines.append("*No specific focus set. Use `/voice-dump` or `/sync-context` to set priorities.*")
    lines.append("")

    # Proactive Recommendations
    lines.append("## Proactive Recommendations")
    lines.append("")
    if profile_analysis:
        strengths = profile_analysis.get("strengths", [])
        overall = profile_analysis.get("overall_readiness", "")
        if overall:
            lines.append(f"**Overall:** {overall}")
            lines.append("")
        if strengths:
            lines.append("**Keep doing:**")
            for s in strengths[:5]:
                lines.append(f"- {s}")
            lines.append("")
    lines.append(f"*See [[advisor/recommendations/latest|full recommendations]] for detailed gap analysis.*")
    lines.append("")

    # Stats footer
    lines.append("---")
    lines.append(f"*Claims resolved: {claims_resolved} | Syntheses: {len(syntheses)} | Gaps detected: {len(gaps)}*")

    DAILY_BRIEF.parent.mkdir(parents=True, exist_ok=True)
    DAILY_BRIEF.write_text("\n".join(lines))
    log.info("  Updated: %s", DAILY_BRIEF.relative_to(VAULT_ROOT))


# ═══════════════════════════════════════════════════════════════════════════
# LOGGING
# ═══════════════════════════════════════════════════════════════════════════

def log_stats(stats: dict, runtime: float):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    if not LOG_FILE.exists():
        LOG_FILE.write_text("date\tclaims_resolved\tsyntheses_created\tgaps_detected\truntime_seconds\n")
    with open(LOG_FILE, "a") as f:
        f.write(f"{now}\t{stats.get('claims_resolved', 0)}\t{stats.get('syntheses_created', 0)}\t{stats.get('gaps_detected', 0)}\t{runtime:.0f}\n")


# ═══════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════

def run_thinker(dry_run: bool = False):
    log.info("╔══════════════════════════════════════════════════════════╗")
    log.info("║          THINKER — REASONING LAYER                     ║")
    log.info("╚══════════════════════════════════════════════════════════╝")

    start_time = time.time()
    profile = load_profile()
    log.info("Profile loaded: %d chars", len(profile))

    if dry_run:
        log.info("\n── DRY RUN ──")
        conflicts = load_json(CONFLICTS_FILE)
        unresolved = [c for c in conflicts if not c.get("resolved", False)]
        queue = load_json(CURIOSITY_QUEUE)
        queued = [c for c in queue.get("claims", []) if not c.get("investigated", False)]
        recent = find_recent_knowledge(hours=12)
        priorities = load_json(PRIORITIES_FILE)

        log.info("  Unresolved conflicts: %d", len(unresolved))
        log.info("  Queued claims: %d", len(queued))
        log.info("  Recent knowledge files (12h): %d", len(recent))
        log.info("  Focus topics: %s", priorities.get("focus_topics", []))
        log.info("  Focus queries: %d", len(priorities.get("focus_queries", [])))
        return

    init_gemini()
    stats = {"claims_resolved": 0, "syntheses_created": 0, "gaps_detected": 0}

    # Step 1: Curiosity Resolution
    try:
        resolve_curiosity(stats)
    except Exception:
        log.error("Step 1 (Curiosity Resolution) failed:\n%s", traceback.format_exc())

    # Step 2: Knowledge Synthesis
    syntheses = []
    try:
        syntheses = synthesize_patterns(stats)
    except Exception:
        log.error("Step 2 (Knowledge Synthesis) failed:\n%s", traceback.format_exc())

    # Step 3: Context-Aware Focus
    gaps = []
    try:
        gaps = detect_gaps(stats)
    except Exception:
        log.error("Step 3 (Context-Aware Focus) failed:\n%s", traceback.format_exc())

    # Step 4: Profile Gap Check
    profile_analysis = None
    try:
        profile_analysis = check_profile_gaps(stats)
    except Exception:
        log.error("Step 4 (Profile Gap Check) failed:\n%s", traceback.format_exc())

    # Step 5: Daily Brief
    try:
        generate_daily_brief(stats["claims_resolved"], syntheses, gaps, profile_analysis)
    except Exception:
        log.error("Step 5 (Daily Brief) failed:\n%s", traceback.format_exc())

    runtime = time.time() - start_time
    log_stats(stats, runtime)

    log.info("\n" + "═" * 60)
    log.info("THINKER COMPLETE (%.0fs)", runtime)
    log.info("  Claims resolved:    %d", stats["claims_resolved"])
    log.info("  Syntheses created:  %d", stats["syntheses_created"])
    log.info("  Gaps detected:      %d", stats["gaps_detected"])
    log.info("═" * 60)


def show_status():
    if not LOG_FILE.exists():
        print("No thinker runs yet.")
        return
    lines = LOG_FILE.read_text().strip().split("\n")
    if len(lines) <= 1:
        print("No thinker runs yet.")
        return

    print(f"\nThinker Log ({len(lines) - 1} runs):")
    print(f"  {'Date':<20} {'Claims':<10} {'Syntheses':<12} {'Gaps':<8} {'Runtime':<10}")
    print(f"  {'─'*20} {'─'*10} {'─'*12} {'─'*8} {'─'*10}")
    for line in lines[-6:]:
        if line.startswith("date"):
            continue
        parts = line.split("\t")
        if len(parts) >= 5:
            print(f"  {parts[0]:<20} {parts[1]:<10} {parts[2]:<12} {parts[3]:<8} {parts[4]:<10}s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="PreMed Thinker — Reasoning Layer")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be processed")
    parser.add_argument("--status", action="store_true", help="Show run history")
    args = parser.parse_args()

    if args.status:
        show_status()
    elif args.dry_run:
        run_thinker(dry_run=True)
    else:
        run_thinker()
