#!/usr/bin/env python3
"""
Application Timeline Tracker — Generates and tracks all milestones for medical school application.

Features:
- Auto-calculates milestones based on target application cycle
- Dependency tracking (e.g., can't write PS without clinical experiences)
- Countdown timers for each milestone
- Weekly alerts for upcoming deadlines
- Integration with profile.md for dynamic timeline updates

Usage:
    python timeline_tracker.py generate   # Generate timeline from profile
    python timeline_tracker.py check      # Check upcoming milestones
    python timeline_tracker.py dashboard  # Generate dashboard
"""

import argparse
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from yt_utils import VAULT_ROOT

TIMELINE_FILE = VAULT_ROOT / "me" / "application-timeline.json"
DASHBOARD_FILE = VAULT_ROOT / "dashboards" / "timeline.md"
PROFILE_PATH = VAULT_ROOT / "me" / "profile.md"

# Milestone templates (months before AMCAS submission)
MILESTONE_TEMPLATES = [
    {
        "name": "Begin Clinical Work",
        "months_before": 24,
        "category": "clinical",
        "priority": "CRITICAL",
        "dependencies": [],
        "description": "Start accumulating patient-facing clinical hours (250+ for T40, 300+ for T20)",
    },
    {
        "name": "Research Ongoing",
        "months_before": 24,
        "category": "research",
        "priority": "HIGH",
        "dependencies": [],
        "description": "Continue VUMC neurology lab work, aim for poster or publication",
    },
    {
        "name": "Complete Prerequisites",
        "months_before": 20,
        "category": "academics",
        "priority": "CRITICAL",
        "dependencies": [],
        "description": "Finish all required coursework (bio, chem, physics, biochem, stats)",
    },
    {
        "name": "Begin MCAT Prep Research",
        "months_before": 18,
        "category": "mcat",
        "priority": "HIGH",
        "dependencies": [],
        "description": "Research MCAT study strategies, review knowledge base guides, plan study schedule",
    },
    {
        "name": "MCAT Study Begins",
        "months_before": 15,
        "category": "mcat",
        "priority": "CRITICAL",
        "dependencies": ["Begin MCAT Prep Research"],
        "description": "Start intensive MCAT study (3-6 months before test date)",
    },
    {
        "name": "Register for MCAT",
        "months_before": 14,
        "category": "mcat",
        "priority": "CRITICAL",
        "dependencies": ["MCAT Study Begins"],
        "description": "Register for MCAT test date (typically 12 months before submission)",
    },
    {
        "name": "Take MCAT",
        "months_before": 12,
        "category": "mcat",
        "priority": "CRITICAL",
        "dependencies": ["Register for MCAT", "MCAT Study Begins"],
        "description": "Take MCAT (scores released ~1 month later)",
    },
    {
        "name": "Request Letters of Recommendation",
        "months_before": 11,
        "category": "letters",
        "priority": "CRITICAL",
        "dependencies": [],
        "description": "Ask 3-5 letter writers (professors, PI, clinical supervisors) - give 2+ months notice",
    },
    {
        "name": "Finalize School List",
        "months_before": 8,
        "category": "school-list",
        "priority": "HIGH",
        "dependencies": ["Take MCAT"],
        "description": "Build final school list (15-25 schools: reach, target, safety)",
    },
    {
        "name": "Draft Personal Statement",
        "months_before": 8,
        "category": "essays",
        "priority": "CRITICAL",
        "dependencies": ["Begin Clinical Work"],
        "description": "Write and revise personal statement (5250 characters)",
    },
    {
        "name": "Complete Work/Activities Section",
        "months_before": 6,
        "category": "essays",
        "priority": "CRITICAL",
        "dependencies": ["Begin Clinical Work"],
        "description": "Write 15 activity descriptions (700 chars each, 3 Most Meaningful at 1325 chars)",
    },
    {
        "name": "Finalize Personal Statement",
        "months_before": 4,
        "category": "essays",
        "priority": "CRITICAL",
        "dependencies": ["Draft Personal Statement"],
        "description": "Final revisions, get feedback from advisors/mentors",
    },
    {
        "name": "Submit AMCAS Application",
        "months_before": 0,
        "category": "application",
        "priority": "CRITICAL",
        "dependencies": ["Finalize Personal Statement", "Complete Work/Activities Section", "Request Letters of Recommendation"],
        "description": "Submit primary application (AMCAS opens early June, submit ASAP for rolling admissions)",
    },
    {
        "name": "AMCAS Verification",
        "months_before": -0.5,
        "category": "application",
        "priority": "HIGH",
        "dependencies": ["Submit AMCAS Application"],
        "description": "Wait for AMCAS verification (2-6 weeks)",
    },
    {
        "name": "Complete Secondary Applications",
        "months_before": -1,
        "category": "essays",
        "priority": "CRITICAL",
        "dependencies": ["AMCAS Verification"],
        "description": "Submit secondaries within 2 weeks of receiving them (rolling basis)",
    },
    {
        "name": "Interview Season",
        "months_before": -4,
        "category": "interviews",
        "priority": "CRITICAL",
        "dependencies": ["Complete Secondary Applications"],
        "description": "Interviews from September - March (prepare answers, research schools, practice)",
    },
    {
        "name": "Acceptances Begin",
        "months_before": -9,
        "category": "decisions",
        "priority": "HIGH",
        "dependencies": ["Interview Season"],
        "description": "Rolling acceptances (October+), must respond within 2 weeks initially",
    },
]


def parse_target_cycle_from_profile():
    """Extract target application cycle from profile.md."""
    if not PROFILE_PATH.exists():
        print(f"WARNING: Profile not found at {PROFILE_PATH}")
        return None

    with open(PROFILE_PATH) as f:
        content = f.read()

    # Look for "targeting YYYY application cycle" or similar
    match = re.search(r"(?:targeting|target|aim|applying)\s+(?:in\s+)?(\d{4})\s+(?:application\s+)?cycle", content, re.IGNORECASE)
    if match:
        return int(match.group(1))

    # Fallback: look for "Timeline: ~X years until applying"
    match = re.search(r"Timeline:.*?~(\d+)\s+years?\s+until\s+applying", content, re.IGNORECASE)
    if match:
        years_until = int(match.group(1))
        return datetime.now().year + years_until

    # Default: 2028 (mentioned in profile)
    return 2028


def calculate_amcas_submission_date(cycle_year):
    """AMCAS opens early June. Calculate submission deadline."""
    # AMCAS opens first week of June each year
    # Best practice: submit within first 2 weeks for rolling admissions
    return datetime(cycle_year, 6, 15, tzinfo=timezone.utc)


def generate_timeline(cycle_year=None):
    """Generate timeline milestones based on target cycle."""
    if not cycle_year:
        cycle_year = parse_target_cycle_from_profile()
        if not cycle_year:
            print("ERROR: Could not determine target application cycle from profile.")
            sys.exit(1)

    print(f"Generating timeline for {cycle_year} application cycle...")

    amcas_date = calculate_amcas_submission_date(cycle_year)
    timeline = {
        "cycle_year": cycle_year,
        "amcas_submission_date": amcas_date.isoformat(),
        "generated_date": datetime.now(timezone.utc).isoformat(),
        "milestones": [],
    }

    for template in MILESTONE_TEMPLATES:
        months_offset = template["months_before"]
        milestone_date = amcas_date - timedelta(days=months_offset * 30)  # Approximate months

        timeline["milestones"].append({
            "name": template["name"],
            "date": milestone_date.isoformat(),
            "category": template["category"],
            "priority": template["priority"],
            "dependencies": template["dependencies"],
            "description": template["description"],
            "status": "pending",
            "completed_date": None,
        })

    # Save timeline
    with open(TIMELINE_FILE, "w") as f:
        json.dump(timeline, f, indent=2)

    print(f"Timeline generated: {len(timeline['milestones'])} milestones")
    print(f"Saved to {TIMELINE_FILE}")

    return timeline


def load_timeline():
    """Load existing timeline or generate if missing."""
    if not TIMELINE_FILE.exists():
        print("No timeline found. Generating...")
        return generate_timeline()

    with open(TIMELINE_FILE) as f:
        return json.load(f)


def check_upcoming_milestones(days=30):
    """Check for milestones coming up in next N days."""
    timeline = load_timeline()
    now = datetime.now(timezone.utc)
    cutoff = now + timedelta(days=days)

    upcoming = []
    for milestone in timeline["milestones"]:
        if milestone["status"] != "pending":
            continue

        ms_date = datetime.fromisoformat(milestone["date"])
        if now <= ms_date <= cutoff:
            days_until = (ms_date - now).days
            upcoming.append({**milestone, "days_until": days_until})

    upcoming.sort(key=lambda x: x["days_until"])
    return upcoming


def generate_dashboard():
    """Generate timeline dashboard with Gantt-style visualization."""
    timeline = load_timeline()
    now = datetime.now(timezone.utc)

    lines = [
        "---",
        "type: timeline",
        f"cycle_year: {timeline['cycle_year']}",
        f"last_updated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        "---",
        "",
        f"# Application Timeline — {timeline['cycle_year']} Cycle",
        "",
        f"*Last updated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}*",
        "",
        f"**AMCAS Submission Target**: {datetime.fromisoformat(timeline['amcas_submission_date']).strftime('%B %d, %Y')}",
        "",
        "## Upcoming Milestones (Next 30 Days)",
        "",
    ]

    upcoming = check_upcoming_milestones(days=30)

    if not upcoming:
        lines.append("✅ No upcoming milestones in the next 30 days.")
    else:
        for ms in upcoming:
            icon = "🚨" if ms["priority"] == "CRITICAL" else "⚠️" if ms["priority"] == "HIGH" else "📌"
            days_str = "TODAY" if ms["days_until"] == 0 else f"{ms['days_until']} days"
            lines.append(f"{icon} **{ms['name']}** — {days_str}")
            lines.append(f"   - {ms['description']}")
            lines.append("")

    lines.append("## All Milestones")
    lines.append("")
    lines.append("| Date | Milestone | Category | Priority | Status |")
    lines.append("|------|-----------|----------|----------|--------|")

    for ms in timeline["milestones"]:
        ms_date = datetime.fromisoformat(ms["date"])
        date_str = ms_date.strftime("%b %Y")
        status_icon = "✅" if ms["status"] == "completed" else "⏳" if ms["status"] == "in_progress" else "📋"

        lines.append(
            f"| {date_str} | **{ms['name']}** | {ms['category']} | {ms['priority']} | {status_icon} {ms['status']} |"
        )

    lines.append("")
    lines.append("## Category Breakdown")
    lines.append("")

    # Count by category
    category_counts = {}
    for ms in timeline["milestones"]:
        cat = ms["category"]
        status = ms["status"]
        if cat not in category_counts:
            category_counts[cat] = {"pending": 0, "in_progress": 0, "completed": 0}
        category_counts[cat][status] += 1

    for category, counts in sorted(category_counts.items()):
        total = sum(counts.values())
        completed = counts["completed"]
        pct = round((completed / total) * 100, 1) if total > 0 else 0
        lines.append(f"**{category.upper()}**: {completed}/{total} completed ({pct}%)")

    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("*This timeline auto-generates based on your target application cycle in profile.md.*")
    lines.append("*To regenerate: `python _system/scripts/timeline_tracker.py generate`*")

    with open(DASHBOARD_FILE, "w") as f:
        f.write("\n".join(lines))

    print(f"\nDashboard generated: {DASHBOARD_FILE}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Application timeline tracker")
    parser.add_argument(
        "action",
        choices=["generate", "check", "dashboard"],
        help="generate: create timeline | check: show upcoming | dashboard: generate dashboard",
    )
    parser.add_argument("--cycle", type=int, help="Target cycle year (default: from profile.md)")
    args = parser.parse_args()

    if args.action == "generate":
        generate_timeline(cycle_year=args.cycle)
        generate_dashboard()
    elif args.action == "check":
        upcoming = check_upcoming_milestones(days=30)
        if not upcoming:
            print("\n✅ No upcoming milestones in the next 30 days.")
        else:
            print("\n🔔 UPCOMING MILESTONES:")
            for ms in upcoming:
                print(f"\n  {ms['name']} — {ms['days_until']} days")
                print(f"  {ms['description']}")
    elif args.action == "dashboard":
        generate_dashboard()
