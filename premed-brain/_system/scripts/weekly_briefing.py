#!/usr/bin/env python3
"""
Weekly Briefing Generator — Autonomous weekly summary of system findings, gaps, and action items.

Runs every Monday (or on demand) to synthesize:
- New knowledge base findings (last 7 days)
- Cycle results updates
- Gap analysis vs competitive benchmarks
- Upcoming deadlines and milestones
- Recommended actions prioritized by urgency

No user input required - fully autonomous.

Usage:
    python weekly_briefing.py          # Generate this week's briefing
    python weekly_briefing.py --date YYYY-MM-DD  # Generate for specific date
"""

import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from yt_utils import VAULT_ROOT

BRIEFINGS_DIR = VAULT_ROOT / "advisor" / "briefings"
BRIEFINGS_DIR.mkdir(parents=True, exist_ok=True)

PROFILE_PATH = VAULT_ROOT / "me" / "profile.md"
PRIORITIES_PATH = VAULT_ROOT / "_system" / "research-priorities.json"
HOURS_LOG_PATH = VAULT_ROOT / "me" / "hours-log.json"
DAILY_BRIEF_PATH = VAULT_ROOT / "dashboards" / "daily-brief.md"
CYCLE_RESULTS_PATH = VAULT_ROOT / "dashboards" / "cycle-results-analysis.md"


def load_recent_knowledge_files(days=7):
    """Find knowledge files created/modified in last N days."""
    knowledge_dir = VAULT_ROOT / "knowledge"
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    recent_files = []
    for md_file in knowledge_dir.rglob("*.md"):
        if md_file.name == "README.md":
            continue

        mtime = datetime.fromtimestamp(md_file.stat().st_mtime, tz=timezone.utc)
        if mtime >= cutoff:
            recent_files.append((md_file, mtime))

    recent_files.sort(key=lambda x: x[1], reverse=True)
    return recent_files


def summarize_recent_findings(recent_files):
    """Summarize new knowledge base findings."""
    if not recent_files:
        return "No new knowledge files added this week."

    topics = defaultdict(int)
    for file_path, _ in recent_files:
        # Topic is the parent directory name
        topic = file_path.parent.name
        topics[topic] += 1

    lines = [f"**{len(recent_files)} new knowledge files** added across topics:"]
    for topic, count in sorted(topics.items(), key=lambda x: x[1], reverse=True)[:5]:
        lines.append(f"  - {topic}: {count} files")

    return "\n".join(lines)


def load_hours_summary():
    """Load hours summary from hours tracker."""
    if not HOURS_LOG_PATH.exists():
        return "No hours logged yet."

    with open(HOURS_LOG_PATH) as f:
        log = json.load(f)

    totals = {}
    for category in ["clinical", "research", "volunteering", "shadowing", "leadership"]:
        entries = log.get(category, [])
        if isinstance(entries, list):
            totals[category] = sum(e["hours"] for e in entries if isinstance(e, dict))
        else:
            totals[category] = 0

    lines = ["**Current hours:**"]
    for category in ["clinical", "research", "volunteering"]:
        lines.append(f"  - {category.title()}: {totals.get(category, 0)}hrs")

    return "\n".join(lines)


def identify_critical_gaps():
    """Identify most critical gaps based on hours and profile."""
    gaps = []

    # Hours gaps
    if HOURS_LOG_PATH.exists():
        with open(HOURS_LOG_PATH) as f:
            log = json.load(f)

        for category in ["clinical", "research", "volunteering"]:
            entries = log.get(category, [])
            total = 0
            if isinstance(entries, list):
                total = sum(e["hours"] for e in entries if isinstance(e, dict))

            if total == 0:
                gaps.append({
                    "type": "hours",
                    "category": category,
                    "severity": "CRITICAL",
                    "message": f"Zero {category} hours — T40 target is {250 if category == 'clinical' else 300 if category == 'research' else 100}hrs",
                })
            elif total < 50:
                gaps.append({
                    "type": "hours",
                    "category": category,
                    "severity": "URGENT",
                    "message": f"{category.title()} hours very low ({total}hrs) — need immediate action",
                })

    # Profile gaps (read from profile.md)
    if PROFILE_PATH.exists():
        with open(PROFILE_PATH) as f:
            profile_content = f.read()

        # Check for missing MCAT score
        if "MCAT:" in profile_content and "TBD" in profile_content:
            # Calculate months until likely MCAT date (assuming ~18 months from now)
            months_until_mcat = 18
            if months_until_mcat <= 6:
                gaps.append({
                    "type": "mcat",
                    "severity": "URGENT",
                    "message": f"MCAT in ~{months_until_mcat} months — begin study plan NOW",
                })

        # Check for GPA placeholder
        if "GPA: TBD" in profile_content:
            gaps.append({
                "type": "academics",
                "severity": "INFO",
                "message": "Update GPA in profile.md when semester ends",
            })

    return gaps


def generate_action_items(gaps):
    """Generate prioritized action items from gaps."""
    actions = []

    for gap in gaps:
        if gap["severity"] == "CRITICAL":
            if gap["type"] == "hours" and gap["category"] == "clinical":
                actions.append({
                    "priority": 1,
                    "action": "🚨 START CLINICAL WORK IMMEDIATELY",
                    "details": "Apply to mental health tech, substance abuse recovery, or free clinic roles THIS WEEK. Zero clinical hours is disqualifying for T20-T40.",
                })
            elif gap["type"] == "hours" and gap["category"] == "research":
                actions.append({
                    "priority": 2,
                    "action": "⚠️ Log research hours from VUMC neurology lab",
                    "details": "Track PPMI dataset hours, MRIQC pipeline work. Estimate retroactive hours if needed.",
                })

        elif gap["severity"] == "URGENT":
            if gap["type"] == "mcat":
                actions.append({
                    "priority": 2,
                    "action": "⚡ Begin MCAT study plan",
                    "details": "Review knowledge base MCAT study guides. Set test date. Register for practice exams.",
                })

    # Add weekly review action
    actions.append({
        "priority": 3,
        "action": "📊 Review weekly briefing",
        "details": "Read this briefing, update profile.md with any new stats, check dashboards.",
    })

    actions.sort(key=lambda x: x["priority"])
    return actions


def generate_briefing(date_str=None):
    """Generate weekly briefing."""
    if date_str:
        date = datetime.fromisoformat(date_str)
    else:
        date = datetime.now(timezone.utc)

    # Generate filename
    date_str_fmt = date.strftime("%Y-%m-%d")
    filename = f"weekly-{date_str_fmt}.md"
    filepath = BRIEFINGS_DIR / filename

    # Load data
    recent_files = load_recent_knowledge_files(days=7)
    findings_summary = summarize_recent_findings(recent_files)
    hours_summary = load_hours_summary()
    gaps = identify_critical_gaps()
    actions = generate_action_items(gaps)

    # Build briefing
    lines = [
        "---",
        f"date: {date_str_fmt}",
        "type: weekly-briefing",
        "auto_generated: true",
        "---",
        "",
        f"# Weekly Briefing — {date.strftime('%B %d, %Y')}",
        "",
        "*Auto-generated weekly summary • No action required unless flagged below*",
        "",
        "## 📊 System Status",
        "",
        findings_summary,
        "",
        hours_summary,
        "",
        "## 🚨 Critical Gaps",
        "",
    ]

    if not gaps:
        lines.append("✅ No critical gaps identified. You're on track!")
    else:
        for gap in gaps:
            if gap["severity"] in ["CRITICAL", "URGENT"]:
                icon = "🚨" if gap["severity"] == "CRITICAL" else "⚠️"
                lines.append(f"{icon} **{gap['severity']}**: {gap['message']}")

    lines.append("")
    lines.append("## ✅ Action Items This Week")
    lines.append("")
    lines.append("*Prioritized by urgency:*")
    lines.append("")

    for i, action in enumerate(actions, 1):
        lines.append(f"{i}. {action['action']}")
        lines.append(f"   - {action['details']}")
        lines.append("")

    lines.append("## 🔍 What the System Learned This Week")
    lines.append("")

    if recent_files:
        lines.append("*Top new insights from harvested content:*")
        lines.append("")
        # Show first 5 recent files as examples
        for file_path, mtime in recent_files[:5]:
            topic = file_path.parent.name
            title = file_path.stem
            lines.append(f"- **{topic}**: {title}")
    else:
        lines.append("*No new content harvested this week — check harvester status.*")

    lines.append("")
    lines.append("## 📅 Upcoming Milestones")
    lines.append("")
    lines.append("*Based on 2028 application cycle timeline:*")
    lines.append("")
    lines.append("- **Now - June 2026**: Build clinical hours foundation (target 50+ by summer)")
    lines.append("- **Fall 2026**: Continue clinical work, begin MCAT prep research")
    lines.append("- **Spring 2027**: MCAT study intensifies, register for test date")
    lines.append("- **Summer 2027**: Take MCAT, continue clinical/research")
    lines.append("- **Fall 2027 - Spring 2028**: Finalize school list, draft personal statement")
    lines.append("- **June 2028**: AMCAS opens, submit application")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("*This briefing auto-generates every Monday. To regenerate: `python _system/scripts/weekly_briefing.py`*")

    # Write briefing
    with open(filepath, "w") as f:
        f.write("\n".join(lines))

    print(f"Weekly briefing generated: {filepath}")
    return filepath


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate weekly briefing")
    parser.add_argument("--date", type=str, help="Generate for specific date (YYYY-MM-DD)")
    args = parser.parse_args()

    generate_briefing(date_str=args.date)
