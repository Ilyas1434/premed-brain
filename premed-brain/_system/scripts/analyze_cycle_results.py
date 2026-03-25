#!/usr/bin/env python3
"""
Cycle Results Analyzer — Aggregates applicant stats from Reddit posts to identify patterns in medical school acceptances.

Reads all Reddit posts with key_stats frontmatter and analyzes:
- GPA/MCAT combinations that got T20 acceptances
- Clinical/research hours for successful applicants
- School-specific admission patterns
- URM/ORM acceptance rates by stats

Outputs: dashboards/cycle-results-analysis.md
"""

import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import yaml

# Vault root
VAULT_ROOT = Path(__file__).resolve().parent.parent.parent

# School tier classifications (simplified for now — can expand)
T10_SCHOOLS = {
    "harvard", "stanford", "hopkins", "ucsf", "penn", "columbia", "duke",
    "washington", "yale", "mayo"
}
T20_SCHOOLS = T10_SCHOOLS | {
    "northwestern", "vanderbilt", "cornell", "ucsd", "michigan", "ucla",
    "pittsburgh", "case western", "mount sinai", "nyu"
}
T40_SCHOOLS = T20_SCHOOLS | {
    "brown", "uchicago", "emory", "usc", "boston university", "rochester",
    "dartmouth", "uva", "unc", "wisconsin", "ohio state", "ut southwestern",
    "einstein", "cincinnati", "stony brook", "miami", "uci", "wake forest",
    "georgetown", "creighton"
}


def extract_frontmatter(file_path: Path) -> dict:
    """Extract YAML frontmatter from markdown file."""
    with open(file_path, "r") as f:
        content = f.read()

    # Match frontmatter between --- delimiters
    match = re.match(r"^---\s*\n(.*?)\n---", content, re.DOTALL)
    if not match:
        return {}

    try:
        return yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError:
        return {}


def classify_school(school_name: str) -> str:
    """Classify school into T10, T20, T40, or Other."""
    if not school_name:
        return "Unknown"

    school_lower = school_name.lower()
    if any(t10 in school_lower for t10 in T10_SCHOOLS):
        return "T10"
    if any(t20 in school_lower for t20 in T20_SCHOOLS):
        return "T20"
    if any(t40 in school_lower for t40 in T40_SCHOOLS):
        return "T40"
    return "Other"


def parse_gpa(gpa_str: str) -> float:
    """Parse GPA string to float."""
    try:
        return float(gpa_str)
    except (ValueError, TypeError):
        return 0.0


def parse_mcat(mcat_str: str) -> int:
    """Parse MCAT string to int."""
    try:
        return int(mcat_str)
    except (ValueError, TypeError):
        return 0


def analyze_cycle_results():
    """Main analysis function."""
    reddit_dir = VAULT_ROOT / "sources" / "reddit"
    all_stats = []

    # Collect all posts with key_stats
    for md_file in reddit_dir.rglob("*.md"):
        if md_file.name == "README.md":
            continue

        fm = extract_frontmatter(md_file)
        key_stats = fm.get("key_stats", {})

        if not key_stats or not isinstance(key_stats, dict):
            continue

        # Add metadata
        key_stats["_title"] = fm.get("title", "")
        key_stats["_url"] = fm.get("url", "")
        key_stats["_flair"] = fm.get("flair", "")
        key_stats["_upvotes"] = fm.get("upvotes", 0)
        key_stats["_date"] = fm.get("date_posted", "")

        all_stats.append(key_stats)

    print(f"Found {len(all_stats)} Reddit posts with key_stats")

    if not all_stats:
        print("No cycle results data yet. Run the Reddit scraper to collect acceptance posts.")
        return

    # Organize by school tier
    by_tier = defaultdict(list)
    by_gpa_mcat = defaultdict(list)
    by_urm_orm = defaultdict(list)

    for stat in all_stats:
        # School tier analysis
        school = stat.get("school", "")
        schools = stat.get("schools", [])
        if schools:
            for s in schools:
                tier = classify_school(s)
                by_tier[tier].append(stat)
        elif school:
            tier = classify_school(school)
            by_tier[tier].append(stat)

        # GPA/MCAT bucket analysis
        gpa = parse_gpa(stat.get("gpa", ""))
        mcat = parse_mcat(stat.get("mcat", ""))
        if gpa and mcat:
            bucket = f"{int(gpa * 10) / 10:.1f} / {mcat // 5 * 5}-{mcat // 5 * 5 + 4}"
            by_gpa_mcat[bucket].append(stat)

        # URM/ORM analysis
        urm_orm = stat.get("urm_orm", "Unknown")
        by_urm_orm[urm_orm].append(stat)

    # Build markdown report
    lines = [
        "---",
        "type: cycle-results-analysis",
        f"last_updated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        f"total_posts: {len(all_stats)}",
        "---",
        "",
        "# Cycle Results Analysis",
        "",
        f"*Last updated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}*",
        "",
        f"**Total Reddit posts with stats:** {len(all_stats)}",
        "",
        "## Acceptances by School Tier",
        "",
    ]

    for tier in ["T10", "T20", "T40", "Other"]:
        count = len(by_tier.get(tier, []))
        if count == 0:
            continue

        lines.append(f"### {tier} Schools ({count} posts)")
        lines.append("")

        # Show stats for this tier
        tier_stats = by_tier[tier]
        gpas = [parse_gpa(s.get("gpa", "")) for s in tier_stats if s.get("gpa")]
        mcats = [parse_mcat(s.get("mcat", "")) for s in tier_stats if s.get("mcat")]

        if gpas:
            avg_gpa = sum(gpas) / len(gpas)
            min_gpa = min(gpas)
            max_gpa = max(gpas)
            lines.append(f"**GPA range:** {min_gpa:.2f} - {max_gpa:.2f} (avg: {avg_gpa:.2f})")

        if mcats:
            avg_mcat = sum(mcats) // len(mcats)
            min_mcat = min(mcats)
            max_mcat = max(mcats)
            lines.append(f"**MCAT range:** {min_mcat} - {max_mcat} (avg: {avg_mcat})")

        lines.append("")

        # List individual posts
        for s in tier_stats[:10]:  # Limit to 10 per tier
            gpa_str = s.get("gpa", "?")
            mcat_str = s.get("mcat", "?")
            school_str = s.get("school") or (s.get("schools", [""])[0] if s.get("schools") else "")
            title = s.get("_title", "")[:60]
            url = s.get("_url", "")

            lines.append(f"- **{gpa_str} / {mcat_str}** → {school_str} — [{title}...]({url})")

        lines.append("")

    # GPA/MCAT bucket analysis
    lines.append("## Acceptances by GPA/MCAT Bucket")
    lines.append("")

    for bucket in sorted(by_gpa_mcat.keys(), reverse=True):
        count = len(by_gpa_mcat[bucket])
        lines.append(f"### {bucket} ({count} posts)")

        # Show schools accepted to in this bucket
        schools = []
        for s in by_gpa_mcat[bucket]:
            if s.get("school"):
                schools.append(s["school"])
            if s.get("schools"):
                schools.extend(s["schools"])

        if schools:
            school_counts = defaultdict(int)
            for sch in schools:
                school_counts[sch] += 1

            lines.append("")
            lines.append("**Schools:**")
            for sch, cnt in sorted(school_counts.items(), key=lambda x: x[1], reverse=True)[:5]:
                lines.append(f"- {sch} ({cnt})")

        lines.append("")

    # URM/ORM analysis
    lines.append("## Acceptances by URM/ORM Status")
    lines.append("")

    for status in ["URM", "ORM", "Unknown"]:
        count = len(by_urm_orm.get(status, []))
        if count == 0:
            continue

        lines.append(f"### {status} ({count} posts)")
        lines.append("")

        # Show average stats
        urm_stats = by_urm_orm[status]
        gpas = [parse_gpa(s.get("gpa", "")) for s in urm_stats if s.get("gpa")]
        mcats = [parse_mcat(s.get("mcat", "")) for s in urm_stats if s.get("mcat")]

        if gpas:
            avg_gpa = sum(gpas) / len(gpas)
            lines.append(f"**Average GPA:** {avg_gpa:.2f}")

        if mcats:
            avg_mcat = sum(mcats) // len(mcats)
            lines.append(f"**Average MCAT:** {avg_mcat}")

        lines.append("")

    # Clinical/research hours analysis
    lines.append("## Extracurricular Hours Summary")
    lines.append("")

    clinical_hours = [int(s.get("clinical_hours", 0)) for s in all_stats if s.get("clinical_hours")]
    research_hours = [int(s.get("research_hours", 0)) for s in all_stats if s.get("research_hours")]
    volunteer_hours = [int(s.get("volunteer_hours", 0)) for s in all_stats if s.get("volunteer_hours")]

    if clinical_hours:
        avg_clinical = sum(clinical_hours) // len(clinical_hours)
        lines.append(f"**Clinical hours:** {len(clinical_hours)} posts reported, avg {avg_clinical} hours")

    if research_hours:
        avg_research = sum(research_hours) // len(research_hours)
        lines.append(f"**Research hours:** {len(research_hours)} posts reported, avg {avg_research} hours")

    if volunteer_hours:
        avg_volunteer = sum(volunteer_hours) // len(volunteer_hours)
        lines.append(f"**Volunteer hours:** {len(volunteer_hours)} posts reported, avg {avg_volunteer} hours")

    pubs = [int(s.get("publications", 0)) for s in all_stats if s.get("publications")]
    if pubs:
        avg_pubs = sum(pubs) / len(pubs)
        lines.append(f"**Publications:** {len(pubs)} posts reported, avg {avg_pubs:.1f} pubs")

    lines.append("")

    # Key insights
    lines.append("## Key Insights")
    lines.append("")
    lines.append("*Auto-generated insights from Reddit cycle results data:*")
    lines.append("")

    if len(by_tier["T20"]) > 0:
        t20_gpas = [parse_gpa(s.get("gpa", "")) for s in by_tier["T20"] if s.get("gpa")]
        t20_mcats = [parse_mcat(s.get("mcat", "")) for s in by_tier["T20"] if s.get("mcat")]

        if t20_gpas and t20_mcats:
            avg_t20_gpa = sum(t20_gpas) / len(t20_gpas)
            avg_t20_mcat = sum(t20_mcats) // len(t20_mcats)
            lines.append(f"- **T20 average stats:** {avg_t20_gpa:.2f} GPA / {avg_t20_mcat} MCAT (n={len(by_tier['T20'])})")

    if clinical_hours:
        lines.append(f"- **Clinical hours:** Successful applicants averaged {avg_clinical} hours (n={len(clinical_hours)})")

    if research_hours:
        lines.append(f"- **Research hours:** Successful applicants averaged {avg_research} hours (n={len(research_hours)})")

    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("*This dashboard is auto-generated from Reddit r/premed posts with acceptance data.*")
    lines.append("*Run `python _system/scripts/analyze_cycle_results.py` to refresh.*")
    lines.append("")

    # Write to dashboard
    output_path = VAULT_ROOT / "dashboards" / "cycle-results-analysis.md"
    with open(output_path, "w") as f:
        f.write("\n".join(lines))

    print(f"\nDashboard written to: {output_path}")


if __name__ == "__main__":
    analyze_cycle_results()
