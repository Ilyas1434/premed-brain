# 🤖 Automation Status

**Last Updated**: 2026-03-19 23:25 UTC

---

## ✅ ACTIVE - Running Automatically

The following systems are now **running on autopilot via cron jobs**:

### Daily (Every Day at 8am)
```bash
auto_manager.py daily
```
- ✅ Hours tracker update (scans voice dumps, updates totals)
- ✅ Timeline milestone check (flags upcoming deadlines)
- ✅ Cycle results analysis (updates from Reddit data)
- 🚨 Critical alerts logged to `_system/auto-manager.log`

**Output**: Updates `dashboards/hours-summary.md`, checks timeline

---

### Weekly (Every Monday at 9am)
```bash
auto_manager.py weekly
```
- ✅ Hours dashboard regenerated
- ✅ Timeline dashboard regenerated
- ✅ **Weekly briefing** generated at `advisor/briefings/weekly-YYYY-MM-DD.md`
- ✅ Cycle results analysis updated
- 🚨 **Critical alerts** identified and logged

**Output**: New weekly briefing with action items, updated dashboards

---

### Harvester (Every 6 Hours)
```bash
harvester.py --once
```
- ✅ YouTube frontier search (new videos from tier-1 channels + priority queries)
- ✅ Reddit scraper (r/premed, r/mcat with enhanced stat extraction)
- ✅ Blog article fetcher (Shemmassian, Med School Insiders)
- ✅ **PDF harvester** (AAMC reports, school guides) — runs every 24hrs within this cycle
- ✅ Ollama filtering for relevance
- ✅ Knowledge base synthesis

**Output**: New files in `knowledge/`, updates to `dashboards/daily-brief.md`

---

### Existing Jobs (Preserved)
```bash
thinker.py (7am, 7pm daily)
curiosity-engine (6am daily)
```
- ✅ Thinker: Gap analysis, recommendations
- ✅ Curiosity engine: Identifies interesting claims, spawns sub-research

---

## 📊 Current System Status

**Hours Logged**:
- Clinical: **0hrs** (Target: 250hrs T40) 🚨 CRITICAL
- Research: **0hrs** (Target: 300hrs T40) 🚨 CRITICAL
- Volunteering: **0hrs** (Target: 100hrs T40) 🚨 CRITICAL

**Knowledge Base**:
- **517 files** added this week
- Top topics: school-profiles (102), MCAT strategies, admissions data

**Timeline**:
- **17 milestones** generated (now → June 2028)
- Next critical: **Begin Clinical Work** (Jun 2026, ~3 months)

**Reddit Cycle Results**:
- Enhanced extraction active (GPA, MCAT, hours, schools, URM/ORM)
- Dashboard will populate as more cycle results posts are scraped

---

## 📋 Logs & Monitoring

Check these files to see what the system is doing:

- `_system/auto-manager.log` — Daily/weekly automation runs
- `_system/harvester.log` — Content harvesting (YouTube, Reddit, articles, PDFs)
- `_system/thinker-stdout.log` — Gap analysis and recommendations
- `_system/curiosity-engine.log` — Sub-research investigations

**View latest activity**:
```bash
tail -50 _system/auto-manager.log
tail -50 _system/harvester.log
```

---

## 🔍 Where to Find Outputs

**Daily**:
- `dashboards/hours-summary.md` — Your progress vs targets
- `dashboards/timeline.md` — Milestones countdown
- `dashboards/daily-brief.md` — Latest harvester findings

**Weekly** (Every Monday):
- `advisor/briefings/weekly-YYYY-MM-DD.md` — **READ THIS** for action items

**As Updated**:
- `dashboards/cycle-results-analysis.md` — Reddit acceptance data
- `knowledge/` — Growing knowledge base (517+ files)

---

## 🛠️ Manual Override

**Run everything right now**:
```bash
cd ~/premed-brain/premed-brain
source ~/autoresearch-env/venv/bin/activate
python _system/scripts/auto_manager.py now
```

**Run specific systems**:
```bash
python _system/scripts/hours_tracker.py update      # Update hours
python _system/scripts/timeline_tracker.py check    # Check milestones
python _system/scripts/weekly_briefing.py           # Generate briefing
python _system/scripts/analyze_cycle_results.py     # Analyze Reddit data
```

**Check cron schedule**:
```bash
crontab -l
```

**View live logs**:
```bash
tail -f _system/auto-manager.log     # Watch automation runs
tail -f _system/harvester.log         # Watch content ingestion
```

---

## ⚙️ System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     CRON SCHEDULER                          │
│  Daily (8am) | Weekly (Mon 9am) | Harvester (every 6hrs)   │
└──────────────────┬──────────────────────────────────────────┘
                   │
                   ▼
         ┌─────────────────────┐
         │   AUTO_MANAGER.PY   │  ← Orchestrator
         └─────────┬───────────┘
                   │
         ┌─────────┴──────────────────────────────┐
         │                                        │
         ▼                                        ▼
┌────────────────────┐                  ┌──────────────────┐
│  DAILY ROUTINE     │                  │  WEEKLY ROUTINE  │
├────────────────────┤                  ├──────────────────┤
│ • Hours update     │                  │ • Dashboards     │
│ • Timeline check   │                  │ • Weekly brief   │
│ • Cycle analysis   │                  │ • Gap analysis   │
└────────────────────┘                  └──────────────────┘
         │                                        │
         └────────────┬───────────────────────────┘
                      │
                      ▼
            ┌──────────────────┐
            │   OUTPUTS        │
            ├──────────────────┤
            │ • Dashboards     │
            │ • Briefings      │
            │ • Alerts         │
            │ • Logs           │
            └──────────────────┘
```

---

## 🎯 What Happens Next

**The system is now autonomous.** Here's what it will do without your input:

1. **Daily (8am)**: Check your progress, scan for new hours, flag upcoming milestones
2. **Weekly (Mon 9am)**: Generate comprehensive briefing with prioritized action items
3. **Every 6hrs**: Harvest new knowledge (YouTube, Reddit, articles, PDFs)
4. **Continuous**: Learn from cycle results, update benchmarks, identify gaps

**You only need to**:
- Read Monday briefings for action items
- Log hours via `/voice-dump` or `/log-hours`
- Update `me/profile.md` when stats change (GPA, test scores)

**The system handles**:
- Tracking your progress
- Researching medical schools
- Analyzing successful applicants
- Flagging gaps and deadlines
- Generating action plans

---

## 🚨 Current Critical Actions

From latest auto-manager run (2026-03-19 23:25 UTC):

1. **🚨 START CLINICAL WORK IMMEDIATELY**
   - Zero clinical hours logged
   - T40 target: 250hrs
   - Apply to mental health tech, substance abuse recovery, or free clinic THIS WEEK

2. **⚠️ LOG RESEARCH HOURS**
   - Zero research hours logged
   - Estimate retroactive hours from VUMC neurology lab (PPMI datasets, MRIQC pipeline work)

3. **📊 REVIEW WEEKLY BRIEFING**
   - Read `advisor/briefings/weekly-2026-03-19.md`
   - Check dashboards for progress updates

---

*System is live. Next auto-run: Tomorrow at 8am (daily) and Monday 9am (weekly).*
*Check logs: `tail -f _system/auto-manager.log`*
