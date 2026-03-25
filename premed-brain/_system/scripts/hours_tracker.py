#!/usr/bin/env python3
"""
Hours Tracking System — Automatically tracks clinical, research, volunteering, shadowing, and leadership hours.

Features:
- Auto-extracts hours from voice dumps and session logs
- Maintains running totals in me/hours-log.json
- Generates dashboard at dashboards/hours-summary.md
- Compares against competitive benchmarks from cycle results
- Alerts when falling behind target pace

Usage:
    python hours_tracker.py update    # Update hours from recent logs
    python hours_tracker.py dashboard # Generate dashboard
    python hours_tracker.py check     # Check progress vs targets
"""

import argparse
import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from yt_utils import VAULT_ROOT

HOURS_LOG = VAULT_ROOT / "me" / "hours-log.json"
DASHBOARD = VAULT_ROOT / "dashboards" / "hours-summary.md"

# Competitive benchmarks from cycle results analysis and knowledge base
BENCHMARKS = {
    "T20": {
        "clinical": 300,
        "research": 500,
        "volunteering": 150,
        "shadowing": 50,
        "leadership": 200,
    },
    "T40": {
        "clinical": 250,
        "research": 300,
        "volunteering": 100,
        "shadowing": 40,
        "leadership": 150,
    },
}

# Patterns for extracting hours from text
HOURS_PATTERNS = {
    "clinical": re.compile(r"(\d+)\s*(?:hours?|hrs?)\s*(?:of\s*)?(?:clinical|patient\s*care|hospital|clinic|ER|emergency)", re.IGNORECASE),
    "research": re.compile(r"(\d+)\s*(?:hours?|hrs?)\s*(?:of\s*)?(?:research|lab)", re.IGNORECASE),
    "volunteering": re.compile(r"(\d+)\s*(?:hours?|hrs?)\s*(?:of\s*)?(?:volunteer|service|community)", re.IGNORECASE),
    "shadowing": re.compile(r"(\d+)\s*(?:hours?|hrs?)\s*(?:of\s*)?shadowing", re.IGNORECASE),
    "leadership": re.compile(r"(\d+)\s*(?:hours?|hrs?)\s*(?:of\s*)?(?:leadership|president|director|founder)", re.IGNORECASE),
}


def load_hours_log():
    """Load hours log or create empty one."""
    if HOURS_LOG.exists():
        with open(HOURS_LOG) as f:
            return json.load(f)

    return {
        "clinical": [],
        "research": [],
        "volunteering": [],
        "shadowing": [],
        "leadership": [],
        "last_updated": datetime.now(timezone.utc).isoformat(),
    }


def save_hours_log(log):
    """Save hours log to file."""
    log["last_updated"] = datetime.now(timezone.utc).isoformat()
    with open(HOURS_LOG, "w") as f:
        json.dump(log, f, indent=2)
    print(f"Hours log saved to {HOURS_LOG}")


def extract_hours_from_text(text, category):
    """Extract hours from text for a given category."""
    pattern = HOURS_PATTERNS.get(category)
    if not pattern:
        return []

    matches = pattern.findall(text)
    return [int(m) for m in matches]


def scan_voice_dumps():
    """Scan all voice dump files for hours mentions."""
    voice_dumps_dir = VAULT_ROOT / "advisor" / "sessions"
    if not voice_dumps_dir.exists():
        return {}

    findings = defaultdict(list)

    for dump_file in voice_dumps_dir.glob("voice-dump-*.md"):
        with open(dump_file) as f:
            content = f.read()

        date = dump_file.stem.replace("voice-dump-", "")

        for category in HOURS_PATTERNS.keys():
            hours_found = extract_hours_from_text(content, category)
            for hours in hours_found:
                findings[category].append({
                    "date": date,
                    "hours": hours,
                    "source": dump_file.name,
                    "auto_detected": True,
                })

    return findings


def calculate_totals(log):
    """Calculate total hours by category."""
    totals = {}
    for category, entries in log.items():
        if category == "last_updated":
            continue
        # Handle case where entries might be empty list
        if not isinstance(entries, list):
            continue
        totals[category] = sum(entry["hours"] for entry in entries if isinstance(entry, dict))
    return totals


def calculate_weekly_pace(log, target_hours, weeks_until_application):
    """Calculate required weekly hours to hit target."""
    totals = calculate_totals(log)
    required_pace = {}

    for category, target in target_hours.items():
        current = totals.get(category, 0)
        remaining = max(0, target - current)
        weekly = remaining / max(1, weeks_until_application)
        required_pace[category] = {
            "current": current,
            "target": target,
            "remaining": remaining,
            "weekly_needed": round(weekly, 1),
        }

    return required_pace


def update_hours():
    """Scan for new hours and update log."""
    print("Scanning for hours from voice dumps...")
    findings = scan_voice_dumps()

    if not findings:
        print("No hours found in voice dumps yet.")
        return

    log = load_hours_log()

    # Add new findings (avoiding duplicates by source + date)
    for category, entries in findings.items():
        existing_keys = {(e["source"], e["date"]) for e in log[category]}

        for entry in entries:
            key = (entry["source"], entry["date"])
            if key not in existing_keys:
                log[category].append(entry)
                print(f"  Added: {entry['hours']}hrs {category} from {entry['source']}")

    save_hours_log(log)


def generate_dashboard():
    """Generate hours summary dashboard."""
    log = load_hours_log()
    totals = calculate_totals(log)

    # Assume 2028 application cycle = June 2028 (105 weeks from now as of March 2026)
    # This should be calculated dynamically based on profile.md target cycle
    weeks_until_app = 105

    t20_pace = calculate_weekly_pace(log, BENCHMARKS["T20"], weeks_until_app)
    t40_pace = calculate_weekly_pace(log, BENCHMARKS["T40"], weeks_until_app)

    lines = [
        "---",
        "type: hours-summary",
        f"last_updated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        "---",
        "",
        "# Hours Summary Dashboard",
        "",
        f"*Last updated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}*",
        "",
        "## Current Totals",
        "",
        "| Category | Hours | T40 Target | T20 Target | Progress to T40 | Progress to T20 |",
        "|----------|-------|------------|------------|-----------------|-----------------|",
    ]

    for category in ["clinical", "research", "volunteering", "shadowing", "leadership"]:
        current = totals.get(category, 0)
        t40_target = BENCHMARKS["T40"][category]
        t20_target = BENCHMARKS["T20"][category]

        t40_pct = round((current / t40_target) * 100, 1) if t40_target > 0 else 0
        t20_pct = round((current / t20_target) * 100, 1) if t20_target > 0 else 0

        t40_bar = "█" * int(t40_pct / 10) + "░" * (10 - int(t40_pct / 10))
        t20_bar = "█" * int(t20_pct / 10) + "░" * (10 - int(t20_pct / 10))

        lines.append(
            f"| **{category.title()}** | {current} | {t40_target} | {t20_target} | {t40_bar} {t40_pct}% | {t20_bar} {t20_pct}% |"
        )

    lines.append("")
    lines.append("## Weekly Pace Needed (T40 Target)")
    lines.append("")
    lines.append(f"*Assuming {weeks_until_app} weeks until application (June 2028)*")
    lines.append("")
    lines.append("| Category | Current | Target | Remaining | Weekly Hrs Needed |")
    lines.append("|----------|---------|--------|-----------|-------------------|")

    for category in ["clinical", "research", "volunteering", "shadowing", "leadership"]:
        pace = t40_pace[category]
        lines.append(
            f"| **{category.title()}** | {pace['current']} | {pace['target']} | {pace['remaining']} | **{pace['weekly_needed']}** |"
        )

    lines.append("")
    lines.append("## Alerts & Recommendations")
    lines.append("")

    # Generate alerts based on gaps
    alerts = []
    for category in ["clinical", "research", "volunteering"]:
        current = totals.get(category, 0)
        t40_target = BENCHMARKS["T40"][category]

        if current == 0:
            alerts.append(f"🚨 **CRITICAL**: Zero {category} hours logged. T40 target is {t40_target} hours.")
        elif current < t40_target * 0.25:
            alerts.append(f"⚠️ **URGENT**: {category.title()} hours significantly below target ({current}/{t40_target}).")
        elif current < t40_target * 0.5:
            alerts.append(f"⚡ **ACTION NEEDED**: {category.title()} hours need attention ({current}/{t40_target}).")

    if not alerts:
        lines.append("✅ All categories on track!")
    else:
        for alert in alerts:
            lines.append(f"- {alert}")

    lines.append("")
    lines.append("## Activity Log")
    lines.append("")

    # Show recent activity
    all_entries = []
    for category, entries in log.items():
        if category == "last_updated":
            continue
        if not isinstance(entries, list):
            continue
        for entry in entries:
            if isinstance(entry, dict):
                all_entries.append({**entry, "category": category})

    all_entries.sort(key=lambda x: x["date"], reverse=True)

    if all_entries:
        lines.append("*Most recent 20 entries:*")
        lines.append("")
        for entry in all_entries[:20]:
            lines.append(
                f"- **{entry['date']}**: {entry['hours']}hrs {entry['category']} (source: {entry['source']})"
            )
    else:
        lines.append("*No hours logged yet. Use `/voice-dump` or `/log-hours` to start tracking.*")

    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("*This dashboard auto-updates when hours are logged via voice dumps or manual entry.*")
    lines.append("*Run `python _system/scripts/hours_tracker.py update` to refresh.*")

    # Write dashboard
    with open(DASHBOARD, "w") as f:
        f.write("\n".join(lines))

    print(f"\nDashboard generated at {DASHBOARD}")


def check_progress():
    """Print current progress summary."""
    log = load_hours_log()
    totals = calculate_totals(log)

    print("\n" + "=" * 60)
    print("HOURS PROGRESS CHECK")
    print("=" * 60)

    for category in ["clinical", "research", "volunteering", "shadowing", "leadership"]:
        current = totals.get(category, 0)
        t40_target = BENCHMARKS["T40"][category]
        t20_target = BENCHMARKS["T20"][category]

        print(f"\n{category.upper()}:")
        print(f"  Current: {current}hrs")
        print(f"  T40 target: {t40_target}hrs ({round((current/t40_target)*100, 1)}% complete)")
        print(f"  T20 target: {t20_target}hrs ({round((current/t20_target)*100, 1)}% complete)")

    print("\n" + "=" * 60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Track pre-med hours")
    parser.add_argument(
        "action",
        choices=["update", "dashboard", "check"],
        help="update: scan for new hours | dashboard: generate dashboard | check: print summary",
    )
    args = parser.parse_args()

    if args.action == "update":
        update_hours()
        generate_dashboard()
    elif args.action == "dashboard":
        generate_dashboard()
    elif args.action == "check":
        check_progress()
