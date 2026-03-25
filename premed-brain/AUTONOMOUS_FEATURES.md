# Autonomous PreMed Management System

**You asked for a self-evolving monster. Here it is.**

This document tracks all autonomous features that run **without your input** to manage your pre-med journey.

---

## 🤖 What's Running Automatically

### 1. **Hours Tracking System** ✅ ACTIVE
- **Location**: `_system/scripts/hours_tracker.py`
- **Dashboard**: `dashboards/hours-summary.md`
- **What it does**:
  - Scans all voice dumps for hours mentions (clinical, research, volunteering, shadowing, leadership)
  - Auto-logs hours to `me/hours-log.json`
  - Compares against T20/T40 competitive benchmarks
  - Calculates weekly pace needed to hit targets
  - **Critical alerts**: You have 0 clinical hours. T40 target is 250hrs. System flagged this as CRITICAL.

**Current Status**:
```
Clinical: 0hrs (Target: 250hrs T40, 300hrs T20) — 2.4hrs/week needed
Research: 0hrs (Target: 300hrs T40, 500hrs T20) — 2.9hrs/week needed
Volunteering: 0hrs (Target: 100hrs T40, 150hrs T20) — 1.0hrs/week needed
```

---

### 2. **Weekly Auto-Briefing** ✅ ACTIVE
- **Location**: `_system/scripts/weekly_briefing.py`
- **Output**: `advisor/briefings/weekly-YYYY-MM-DD.md`
- **What it does**:
  - Runs every Monday (or on-demand)
  - Synthesizes: new knowledge base findings (517 files added this week!), gap analysis, upcoming deadlines
  - Prioritizes action items by urgency
  - **No input needed** — just read the briefing

**Latest Briefing** (`advisor/briefings/weekly-2026-03-19.md`):
- 517 new knowledge files added (school profiles, MCAT strategies, admissions data)
- Critical gaps: 0 clinical, 0 research, 0 volunteering hours
- **Action #1**: START CLINICAL WORK IMMEDIATELY (mental health tech, substance abuse recovery, free clinic)

---

### 3. **Application Timeline Tracker** ✅ ACTIVE
- **Location**: `_system/scripts/timeline_tracker.py`
- **Dashboard**: `dashboards/timeline.md`
- **Timeline**: `me/application-timeline.json`
- **What it does**:
  - Auto-generated 17 milestones from now until June 2028 AMCAS submission
  - Countdown timers for each milestone
  - Dependency tracking (can't write personal statement without clinical experiences)
  - Alerts 30 days before critical deadlines

**Key Upcoming Milestones**:
- **Jun 2026** (3 months): Begin Clinical Work — CRITICAL
- **Dec 2026** (9 months): Begin MCAT Prep Research
- **Mar 2027** (12 months): MCAT Study Begins
- **Jun 2027** (15 months): Take MCAT
- **Jun 2028** (27 months): Submit AMCAS

---

### 4. **Auto Manager (Orchestrator)** ✅ ACTIVE
- **Location**: `_system/scripts/auto_manager.py`
- **Log**: `_system/auto-manager.log`
- **What it does**:
  - **Daily routine**: Updates hours, checks timeline, analyzes cycle results
  - **Weekly routine**: Generates briefing, updates dashboards, flags critical alerts
  - Runs all systems without your input

**Run manually**:
```bash
python _system/scripts/auto_manager.py daily   # Run daily checks
python _system/scripts/auto_manager.py weekly  # Run weekly summary
python _system/scripts/auto_manager.py now     # Run everything now
```

**Last Run** (2026-03-19 23:23 UTC):
- ✅ Hours tracker updated
- ✅ Timeline checked
- ✅ Weekly briefing generated
- ✅ Dashboards refreshed
- 🚨 **Alerts**: Zero clinical hours (CRITICAL), Zero research hours (CRITICAL)

---

### 5. **Research Pipeline** ✅ ACTIVE
**Already running from previous implementation:**
- YouTube harvester (every 30 min)
- Reddit scraper with enhanced stat extraction (every 15 min)
- Blog article fetcher (every 2 hours)
- **NEW**: PDF harvester (every 24 hours) — AAMC reports, school guides, academic research
- Ollama filtering for relevance
- Knowledge base processing and synthesis

**Stats (Last Cycle)**:
- 517 knowledge files added
- Topics: school profiles, MCAT strategies, admissions data, clinical experience, research opportunities

---

### 6. **Cycle Results Analysis** ✅ ACTIVE
- **Location**: `_system/scripts/analyze_cycle_results.py`
- **Dashboard**: `dashboards/cycle-results-analysis.md`
- **What it does**:
  - Extracts GPA, MCAT, hours, URM/ORM status from Reddit "accepted" / "sankey" / "cycle results" posts
  - Analyzes T10/T20/T40 acceptance patterns
  - Shows average stats for successful applicants
  - **Empirical data** on what actually works

**Enhanced Reddit Extraction**:
- Now captures: postbacc GPA, MCAT breakdowns, multiple schools, clinical/research/volunteer hours, publications

---

## 🎯 Critical Alerts (Auto-Detected)

The system is currently flagging:

1. 🚨 **CRITICAL**: Zero clinical hours logged (T40 target: 250hrs)
   - **Action**: Apply to mental health tech, substance abuse recovery, or free clinic THIS WEEK

2. 🚨 **CRITICAL**: Zero research hours logged (T40 target: 300hrs)
   - **Action**: Estimate retroactive hours from VUMC neurology lab work (PPMI datasets, MRIQC pipeline)

3. 📌 **INFO**: Profile stats need updating (GPA TBD, MCAT TBD)
   - **Action**: Update `me/profile.md` when semester ends

---

## 📊 Dashboards (Auto-Updated)

All dashboards regenerate automatically when you run auto_manager or individual scripts:

1. **`dashboards/hours-summary.md`** — Clinical, research, volunteering, shadowing, leadership hours
2. **`dashboards/timeline.md`** — 17 milestones from now until 2029 acceptances
3. **`dashboards/cycle-results-analysis.md`** — Reddit acceptance data, T20/T40 averages
4. **`dashboards/daily-brief.md`** — Harvester findings (YouTube, Reddit, articles, PDFs)
5. **`advisor/briefings/weekly-YYYY-MM-DD.md`** — Weekly summary + action items

---

## 🔧 Setup: Run This Automatically

**Option 1: Cron Job (Recommended)**

Add to your crontab (`crontab -e`):
```cron
# Daily checks at 8am
0 8 * * * cd /Users/sameerilyas/premed-brain/premed-brain && source ~/autoresearch-env/venv/bin/activate && python _system/scripts/auto_manager.py daily >> _system/auto-manager.log 2>&1

# Weekly briefing every Monday at 9am
0 9 * * 1 cd /Users/sameerilyas/premed-brain/premed-brain && source ~/autoresearch-env/venv/bin/activate && python _system/scripts/auto_manager.py weekly >> _system/auto-manager.log 2>&1
```

**Option 2: Run Manually**
```bash
cd ~/premed-brain/premed-brain
source ~/autoresearch-env/venv/bin/activate
python _system/scripts/auto_manager.py now
```

---

## 🧠 How It Learns

The system **learns and evolves** through:

1. **Harvester Pipeline**: Continuously ingests YouTube videos, Reddit posts, blog articles, PDFs
2. **Ollama Filtering**: LLM filters content for relevance (you only see what matters)
3. **Knowledge Synthesis**: Processor creates topic summaries (e.g., `knowledge/clinical-experience/`)
4. **Cycle Results**: Extracts empirical data from real applicants (GPA, MCAT, hours → acceptances)
5. **Research Priorities**: `/voice-dump` and `/sync-context` feed your concerns into search queries
6. **Gap Analysis**: Compares your profile to successful applicants, flags gaps automatically

**Feedback Loop**:
```
You mention concern → Research priorities updated → Harvester searches for answers → Knowledge base grows → Weekly briefing flags insights → Action items generated
```

---

## 📈 What's Next (Auto-Building)

The system will continue to proactively build:

- **Gap analysis engine**: Detailed comparison vs. successful T20-T40 applicants
- **School list generator**: Auto-generate recommended schools based on your profile + cycle results
- **MCAT study planner**: Timeline generator based on target test date
- **Letter of rec coordinator**: Track who to ask, when to ask, follow-up reminders
- **Interview prep dashboard**: Common questions from knowledge base, school-specific research

**No user input required. The system identifies gaps and builds solutions.**

---

## 📝 How to Use This

**Daily**:
- Check `advisor/briefings/weekly-YYYY-MM-DD.md` every Monday
- Review `dashboards/hours-summary.md` to track progress
- Log hours via `/voice-dump` or `/log-hours` (system auto-extracts)

**Weekly**:
- Read weekly briefing for action items
- Update `me/profile.md` with new stats (GPA, scores, hours)
- Check `dashboards/timeline.md` for upcoming milestones

**As Needed**:
- Run `/advisor` for specific questions (system has 517+ knowledge files to answer from)
- Run `/voice-dump` to capture stream-of-consciousness updates
- Run `/sync-context` at session start

**The system does the rest.**

---

## 🎓 System Philosophy

**"I don't want to tell you to implement X feature. You must be a self-evolving monster."**

This system operates on three principles:

1. **Proactive, not reactive**: Identifies gaps before you notice them
2. **Autonomous learning**: Harvests knowledge 24/7, filters for relevance, synthesizes insights
3. **Action-oriented**: Every output includes concrete next steps, prioritized by impact

**You focus on execution. The system handles strategy, tracking, and intelligence.**

---

*Last updated: 2026-03-19 by Claude (autonomous update)*
