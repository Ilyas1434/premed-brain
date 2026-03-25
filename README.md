# PreMed GigaBrain 🧠

> An AI-powered research and knowledge management system for medical school preparation

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

![MCAT Tracker Dashboard](docs/dashboard-preview.png)

---

## What Is This?

**PreMed GigaBrain** is a comprehensive, AI-driven system for pre-med students that:

- 🔬 **Automatically researches** pre-med advice from blogs, Reddit, YouTube, and other sources
- 📊 **Synthesizes knowledge** into actionable insights with citations
- 🎯 **Tracks your progress** with an advanced dashboard (MCAT prep, clinical hours, activities)
- 🤖 **Acts as your personal advisor** answering questions using your entire knowledge base
- 📝 **Manages context** across sessions, maintaining continuity in your preparation journey
- ⏰ **Runs autonomously** on a schedule to keep your research fresh

Think of it as your **external pre-med brain** that gets smarter over time as it learns the pre-med landscape.

---

## Table of Contents

- [Features](#features)
- [Architecture](#architecture)
- [Quick Start](#quick-start)
- [Setup Guide](#setup-guide)
- [How It Works](#how-it-works)
- [Skills](#skills)
- [MCAT Tracker](#mcat-tracker)
- [Customization](#customization)
- [FAQ](#faq)
- [License](#license)

---

## Features

### 🧠 Core Intelligence

- **Knowledge Vault**: Markdown-based vault organized by topic (MCAT, research, clinical experience, etc.)
- **Automated Research Pipeline**: Daily/frontier crawlers for blogs, Reddit, YouTube
- **Curiosity Engine**: Scans sources for interesting claims and spawns deep-dive investigations
- **Consensus Synthesis**: Aggregates multiple sources into high-confidence summaries
- **Citation Tracking**: Every fact links back to its source

### 📈 MCAT Preparation

- **15-Month Master Plan**: Phase-by-phase roadmap from freshman year to exam day
- **Interactive Dashboard**: Bloomberg Terminal-style tracking OS
  - Daily task checklist (CARS, Anki, UWorld)
  - Full-length score tracking with charts
  - Error log with C/I/F/R categorization
  - Progress visualization
  - Resource usage tracking
- **Resource Compilation**: Every book, Anki deck, question bank, and free resource cataloged

### 🎓 Advisory System

- **Personal Consultant**: Ask questions and get answers with citations from your knowledge base
- **Session Logging**: Every consultation is logged for continuity
- **Priority Detection**: Automatically identifies gaps and adjusts research focus
- **Voice Dump Processing**: Stream-of-consciousness input → structured updates across all files

### ⚙️ Automation

- **Scheduled Research**: Agents can run 24/7 on a VM (optional)
- **Context Sync**: `/sync-context` skill for session check-ins
- **Daily Briefs**: Auto-generated summaries of new findings
- **NotebookLM Integration**: Generate podcasts, study guides, and timelines from your vault

---

## Architecture

```
premed-brain/
├── premed-brain/              # Main knowledge base
│   ├── knowledge/             # Research vault (consensus files, sources)
│   │   ├── mcat-study-tips/
│   │   ├── club-leadership/
│   │   ├── research-experience/
│   │   └── ...
│   ├── me/                    # Your profile and context
│   │   ├── profile.md
│   │   ├── narrative-themes.md
│   │   ├── school-list.md
│   │   └── application-timeline.json
│   ├── advisor/               # Advisory system
│   │   ├── sessions/          # Consultation logs
│   │   └── reports/           # Generated reports (MCAT plan, etc.)
│   ├── skills/                # Custom skills for Claude Code
│   │   ├── advisor/
│   │   ├── daily-research/
│   │   ├── curiosity-engine/
│   │   └── ...
│   ├── _system/               # Pipeline scripts and logs
│   │   ├── scripts/           # Python research scripts
│   │   ├── research-priorities.json
│   │   └── *.log
│   └── CLAUDE.md              # System instructions for Claude
├── mcat-tracker/              # Next.js dashboard (optional)
│   ├── app/
│   ├── components/
│   └── lib/
└── README.md
```

---

## Quick Start

### Prerequisites

- **Claude Code CLI** (required): `npm install -g @anthropic-ai/claude-code`
- **Python 3.8+** (for research scripts)
- **Node.js 20+** (for MCAT tracker dashboard)
- **Anthropic API key** with Claude access

### Installation

```bash
# 1. Clone the repo
git clone https://github.com/yourusername/premed-brain.git
cd premed-brain

# 2. Set up Python environment
python3 -m venv ~/autoresearch-env/venv
source ~/autoresearch-env/venv/bin/activate
pip install -r requirements.txt

# 3. Set your API key
export ANTHROPIC_API_KEY="sk-ant-your-key-here"

# 4. Navigate to the brain
cd premed-brain

# 5. Start using Claude Code
claude
```

### First Commands

```bash
# Ask the advisor a question
/advisor "What clinical experience should I pursue?"

# Generate a daily research brief
/daily-research

# Sync context at the start of a session
/sync-context

# View your MCAT master plan
open advisor/reports/mcat-master-plan.md
```

---

## Setup Guide

### Step 1: Configure Your Profile

Edit `premed-brain/me/profile.md` with your information:

```markdown
# Profile

## Academics
- **University:** [Your University]
- **Year:** Freshman / Sophomore / Junior / Senior
- **Major:** [Your Major]
- **GPA:** [Your GPA]
- **Courses Completed:** [List courses]

## MCAT
- **Target Score:** [e.g., 520+]
- **Planned Test Date:** [e.g., Summer 2027]

## Activities
### Research
- [Project name, PI, hours, etc.]

### Clinical Experience
- [Position, location, hours, etc.]

### Volunteering
- [Organization, role, hours, etc.]

## Application Timeline
- [Key dates and milestones]
```

### Step 2: Set Research Priorities

Edit `premed-brain/_system/research-priorities.json`:

```json
{
  "focus_topics": [
    "MCAT study strategies",
    "clinical experience options",
    "research opportunities"
  ],
  "focus_schools": [
    "Stanford Medical School",
    "Johns Hopkins"
  ],
  "boost_keywords": [
    "MCAT",
    "clinical hours",
    "research"
  ]
}
```

The research pipeline will prioritize these topics.

### Step 3: Run Your First Research Cycle

```bash
cd premed-brain
claude /daily-research
```

This will:
1. Crawl pre-med blogs for new articles
2. Scrape Reddit for high-value posts
3. Search YouTube for relevant videos
4. Process findings through the curiosity engine
5. Generate consensus files
6. Update your dashboard

### Step 4: Launch the MCAT Tracker (Optional)

```bash
cd ../mcat-tracker
npm install
npm run dev
```

Open http://localhost:3000 to see your dashboard.

---

## How It Works

### 1. Knowledge Ingestion

**Sources:**
- Blogs: Shemmassian, Med School Insiders, Prospective Doctor, etc.
- Reddit: r/premed, r/MCAT, r/medicalschool (via .json endpoints, no API key needed)
- YouTube: MCAT high-scorers, pre-med advice channels (yt-dlp for transcripts)

**Pipeline:**
1. **Harvester** (Python scripts in `_system/scripts/`) fetches new content
2. **Processor** converts to markdown and extracts facts
3. **Thinker** (curiosity engine) identifies interesting claims
4. **Synthesizer** aggregates sources into consensus files

**Output:** Structured markdown files in `knowledge/` with citations.

### 2. Advisory System

The `/advisor` skill:
1. Reads `me/profile.md` to understand your context
2. Searches the knowledge vault for relevant information
3. Generates an answer with citations
4. Logs the session to `advisor/sessions/`
5. Updates `research-priorities.json` based on your questions

**Example:**

```
You: /advisor "Should I take the MCAT in spring or fall of junior year?"

Advisor: Based on 12 sources in the vault, the consensus is:

**Spring of junior year (March-May)** is the most common choice because:
- Allows summer after sophomore year for dedicated prep
- Scores arrive before AMCAS opens in June
- If you need to retake, you have fall as a backup

**Fall of junior year (September)** is better if:
- You want a full summer of dedicated prep with no other commitments
- You're taking Biochemistry spring of junior year (critical for B/B section)
- You're planning a gap year

For your timeline (Junior year MCAT, 2028 application), **June 2027** is optimal.

Sources: [links to 12 knowledge base files]
```

### 3. Context Management

**Voice Dump** (`/voice-dump`):
- Paste messy brain dumps → Claude routes updates to correct files
- Hours logged → `me/hours-log.json`
- School impressions → `me/school-list.md`
- Narrative ideas → `me/narrative-themes.md`
- Concerns → `_system/research-priorities.json`

**Sync Context** (`/sync-context`):
- Runs at the start of every session
- "Any updates since last time?"
- Processes updates
- Shows current priorities

### 4. MCAT Tracker Dashboard

Real-time dashboard tracking:
- **Today's tasks**: CARS passages, Anki reviews, UWorld questions
- **Progress charts**: FL scores, study hours, task completion
- **Full-length tracker**: All practice test scores with section breakdown
- **Error log**: C/I/F/R categorized mistakes from practice
- **Timeline**: Days to exam, milestone tracking

All data persists to localStorage (or backend if deployed).

---

## Skills

Skills are pre-built workflows invoked with `/skill-name`.

### Core Skills

| Skill | Command | Description |
|-------|---------|-------------|
| **advisor** | `/advisor "question"` | Personal admissions consultant, cites sources |
| **daily-research** | `/daily-research` | Full pipeline: backlog + frontier + curiosity + synthesis |
| **article-researcher** | `/article-researcher backlog\|frontier` | Crawl pre-med blogs |
| **reddit-researcher** | `/reddit-researcher` | Scrape r/premed, r/MCAT |
| **yt-researcher** | `/yt-researcher backlog\|frontier` | YouTube transcript research |
| **curiosity-engine** | `/curiosity-engine` | Scan sources for interesting claims, spawn investigations |
| **sync-context** | `/sync-context` | Session check-in, route updates |
| **voice-dump** | `/voice-dump` | Process stream-of-consciousness input |
| **log-hours** | `/log-hours "X hrs activity"` | Parse and log clinical/research/volunteer hours |
| **hours-summary** | `/hours-summary` | Print hours totals with targets |
| **notebooklm** | `/notebooklm` | Generate NotebookLM artifacts (podcasts, study guides) |

### Adding Custom Skills

1. Create `premed-brain/skills/your-skill/SKILL.md`
2. Define the skill manifest:

```markdown
---
name: your-skill
trigger: /your-skill
description: What this skill does
---

# Your Skill

Instructions for Claude Code on how to execute this skill.

## Steps
1. Read relevant files
2. Process information
3. Generate output
```

3. Use: `claude /your-skill`

---

## MCAT Tracker

The dashboard is a Next.js app with ShadCN UI components.

### Features

- **Dark Bloomberg Terminal aesthetic**
- **6 main panels:**
  1. Today's Mission (daily checklist)
  2. Progress Charts (4 chart types)
  3. Full-Length Tracker (all FL scores)
  4. Error Log (C/I/F/R categorization)
  5. Resources Hub (one-click links)
  6. Timeline (milestones & countdown)
- **Real-time updates**
- **localStorage persistence**
- **Responsive design**

### Running Standalone

```bash
cd mcat-tracker
npm install
npm run dev
# Open http://localhost:3000
```

### Deploying

```bash
# Vercel
npm install -g vercel
vercel

# Or Netlify, Railway, etc.
```

---

## Customization

### Change Research Sources

Edit `premed-brain/_system/scripts/sources.json`:

```json
{
  "blogs": [
    "https://blog.shemmassianconsulting.com",
    "https://medschoolinsiders.com/blog",
    "your-favorite-blog.com"
  ],
  "subreddits": [
    "premed",
    "MCAT",
    "your-favorite-subreddit"
  ],
  "youtube_channels": [
    "Channel ID 1",
    "Channel ID 2"
  ]
}
```

### Adjust Research Frequency

For automated research on a VM, set up cron jobs:

```bash
# Daily research every 12 hours
0 */12 * * * cd ~/premed-brain/premed-brain && claude /daily-research >> ~/logs/daily-research.log 2>&1

# Curiosity engine every 4 hours
0 */4 * * * cd ~/premed-brain/premed-brain && claude /curiosity-engine >> ~/logs/curiosity.log 2>&1
```

### Customize the Dashboard

Edit `mcat-tracker/app/page.tsx` and component files in `mcat-tracker/components/`.

Color scheme in `mcat-tracker/app/globals.css`:

```css
:root {
  --background: #0a0e1a;
  --panel: #131823;
  --accent: #00d4ff;
  --success: #00ff88;
  --warning: #ffaa00;
  --error: #ff4466;
}
```

---

## FAQ

### How much does this cost?

- **Claude API usage**: ~$10-30/month depending on research frequency
- **Infrastructure**: Free (local) or ~$5-15/month (VM for 24/7 automation)
- **Dashboard**: Free (self-hosted) or ~$0 (Vercel free tier)

### Can I use this for other fields?

Yes! The system is domain-agnostic. Just:
1. Change the sources in `sources.json`
2. Update `me/profile.md` with your field
3. Adjust `research-priorities.json`
4. Modify skills as needed

### Do I need programming knowledge?

No for basic use. Yes if you want to:
- Modify the research pipeline (Python)
- Customize the dashboard (React/TypeScript)
- Build new skills (Markdown + basic scripting)

### How does this compare to Notion/Obsidian?

| Feature | Notion | Obsidian | PreMed GigaBrain |
|---------|--------|----------|------------------|
| Knowledge organization | ✅ | ✅ | ✅ |
| Automated research | ❌ | ❌ | ✅ |
| AI advisor with citations | ❌ | ⚠️ (plugins) | ✅ |
| MCAT tracking dashboard | ❌ | ⚠️ (plugins) | ✅ |
| Self-hosted | ❌ | ✅ | ✅ |
| Free | ⚠️ (limited) | ✅ | ✅ (except API) |

### Is my data private?

Yes. Everything runs locally or on your own VM. The only external calls are:
- Anthropic API (for Claude)
- Public web scraping (Reddit, YouTube, blogs)

No data is shared with third parties.

### Can I contribute?

Absolutely! This is open source. See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

---

## Roadmap

- [ ] Web backend (replace localStorage with PostgreSQL)
- [ ] Multi-user support
- [ ] School list builder with data-driven recommendations
- [ ] Interview prep question bank
- [ ] Personal statement drafting assistant
- [ ] LOR request tracker
- [ ] Mobile app (React Native)
- [ ] Integration with AAMC, AMCAS, CASPer

---

## License

MIT License - see [LICENSE](LICENSE) file.

Built with Claude Code, Next.js, and a lot of coffee ☕

---

## Acknowledgments

- **Claude (Anthropic)** for the AI powering this system
- **r/premed community** for countless insights
- **520+ MCAT scorers** whose advice formed the knowledge base
- **Pre-med bloggers and YouTubers** who generously share their experiences

---

## Contact

Questions? Ideas? Found a bug?

- **Issues**: [GitHub Issues](https://github.com/yourusername/premed-brain/issues)
- **Discussions**: [GitHub Discussions](https://github.com/yourusername/premed-brain/discussions)

---

**Good luck on your medical school journey! 🩺**
