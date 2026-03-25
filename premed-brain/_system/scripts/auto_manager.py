#!/usr/bin/env python3
"""
Auto Manager — Proactive automation orchestrator for PreMed Brain.

This script runs all autonomous features without user input:
- Daily: Update hours, check timeline, scan for gaps
- Weekly: Generate briefing, analyze cycle results, update dashboards
- As needed: Flag critical alerts, update priorities

Designed to be run via cron job or manually.

Usage:
    python auto_manager.py daily    # Run daily checks
    python auto_manager.py weekly   # Run weekly summary
    python auto_manager.py now      # Run everything now
"""

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from yt_utils import VAULT_ROOT

SCRIPTS_DIR = VAULT_ROOT / "_system" / "scripts"
LOG_FILE = VAULT_ROOT / "_system" / "auto-manager.log"


def log(message):
    """Log to file and stdout."""
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    log_line = f"[{timestamp}] {message}"
    print(log_line)

    with open(LOG_FILE, "a") as f:
        f.write(log_line + "\n")


def run_script(script_name, args=None):
    """Run a Python script and return success status."""
    script_path = SCRIPTS_DIR / script_name
    if not script_path.exists():
        log(f"  ❌ Script not found: {script_name}")
        return False

    cmd = [sys.executable, str(script_path)]
    if args:
        cmd.extend(args)

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if result.returncode == 0:
            log(f"  ✅ {script_name} completed successfully")
            return True
        else:
            log(f"  ⚠️ {script_name} exited with code {result.returncode}")
            if result.stderr:
                log(f"     Error: {result.stderr[:200]}")
            return False
    except subprocess.TimeoutExpired:
        log(f"  ⚠️ {script_name} timed out after 5 minutes")
        return False
    except Exception as e:
        log(f"  ❌ {script_name} failed: {e}")
        return False


def daily_routine():
    """Run daily checks and updates."""
    log("\n" + "=" * 60)
    log("DAILY ROUTINE STARTING")
    log("=" * 60)

    tasks = [
        ("hours_tracker.py", ["update"], "Update hours from logs"),
        ("timeline_tracker.py", ["check"], "Check upcoming milestones"),
        ("analyze_cycle_results.py", [], "Update cycle results analysis"),
    ]

    results = []
    for script, args, description in tasks:
        log(f"\n🔄 {description}...")
        success = run_script(script, args)
        results.append((description, success))

    # Summary
    log("\n" + "=" * 60)
    log("DAILY ROUTINE COMPLETE")
    successes = sum(1 for _, success in results if success)
    log(f"  {successes}/{len(results)} tasks completed successfully")
    log("=" * 60)


def weekly_routine():
    """Run weekly summary and updates."""
    log("\n" + "=" * 60)
    log("WEEKLY ROUTINE STARTING")
    log("=" * 60)

    tasks = [
        ("hours_tracker.py", ["dashboard"], "Generate hours dashboard"),
        ("timeline_tracker.py", ["dashboard"], "Generate timeline dashboard"),
        ("weekly_briefing.py", [], "Generate weekly briefing"),
        ("analyze_cycle_results.py", [], "Analyze cycle results"),
    ]

    results = []
    for script, args, description in tasks:
        log(f"\n🔄 {description}...")
        success = run_script(script, args)
        results.append((description, success))

    # Summary
    log("\n" + "=" * 60)
    log("WEEKLY ROUTINE COMPLETE")
    successes = sum(1 for _, success in results if success)
    log(f"  {successes}/{len(results)} tasks completed successfully")
    log("=" * 60)

    # Show critical alerts
    check_critical_alerts()


def check_critical_alerts():
    """Check for critical gaps and log them."""
    log("\n🚨 CRITICAL ALERTS CHECK:")

    # Load hours log
    hours_log_path = VAULT_ROOT / "me" / "hours-log.json"
    if hours_log_path.exists():
        with open(hours_log_path) as f:
            hours_log = json.load(f)

        # Check clinical hours
        clinical_entries = hours_log.get("clinical", [])
        clinical_total = 0
        if isinstance(clinical_entries, list):
            clinical_total = sum(e["hours"] for e in clinical_entries if isinstance(e, dict))

        if clinical_total == 0:
            log("  🚨 CRITICAL: Zero clinical hours logged")
        elif clinical_total < 50:
            log(f"  ⚠️ WARNING: Clinical hours very low ({clinical_total}hrs)")

        # Check research hours
        research_entries = hours_log.get("research", [])
        research_total = 0
        if isinstance(research_entries, list):
            research_total = sum(e["hours"] for e in research_entries if isinstance(e, dict))

        if research_total == 0:
            log("  🚨 CRITICAL: Zero research hours logged")

    # Check timeline
    timeline_path = VAULT_ROOT / "me" / "application-timeline.json"
    if timeline_path.exists():
        with open(timeline_path) as f:
            timeline = json.load(f)

        # Check for overdue milestones
        now = datetime.now(timezone.utc)
        overdue = []
        for ms in timeline["milestones"]:
            if ms["status"] == "pending":
                ms_date = datetime.fromisoformat(ms["date"])
                if ms_date < now and ms["priority"] == "CRITICAL":
                    overdue.append(ms["name"])

        if overdue:
            log(f"  ⚠️ OVERDUE CRITICAL MILESTONES: {', '.join(overdue)}")


def run_now():
    """Run all checks immediately."""
    daily_routine()
    weekly_routine()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Autonomous premed management system")
    parser.add_argument(
        "mode",
        choices=["daily", "weekly", "now"],
        help="daily: run daily checks | weekly: run weekly summary | now: run everything",
    )
    args = parser.parse_args()

    if args.mode == "daily":
        daily_routine()
    elif args.mode == "weekly":
        weekly_routine()
    elif args.mode == "now":
        run_now()
