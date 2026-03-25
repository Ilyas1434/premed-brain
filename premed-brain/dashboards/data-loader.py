#!/usr/bin/env python3
"""
Data Loader for PreMed GigaBrain Dashboard
Reads vault files and serves live data via HTTP endpoint
"""

import json
import os
from pathlib import Path
from datetime import datetime
from http.server import HTTPServer, SimpleHTTPRequestHandler
import re

VAULT_ROOT = Path(__file__).parent.parent

def read_json(path):
    """Safely read JSON file"""
    try:
        if path.exists():
            with open(path) as f:
                return json.load(f)
    except Exception as e:
        print(f"Error reading {path}: {e}")
    return {}

def read_text(path):
    """Safely read text file"""
    try:
        if path.exists():
            return path.read_text()
    except Exception as e:
        print(f"Error reading {path}: {e}")
    return ""

def count_files(directory, pattern="*"):
    """Count files matching pattern in directory"""
    try:
        if not directory.exists():
            return 0
        if "**" in pattern:
            return len(list(directory.glob(pattern)))
        else:
            return len(list(directory.glob(pattern)))
    except Exception as e:
        print(f"Error counting files in {directory}: {e}")
        return 0

def get_directory_stats(directory):
    """Get recursive file count for directory"""
    try:
        if not directory.exists():
            return 0
        return sum(1 for _ in directory.rglob("*") if _.is_file())
    except:
        return 0

def parse_frontmatter(text):
    """Extract YAML frontmatter from markdown"""
    match = re.match(r'^---\n(.*?)\n---', text, re.DOTALL)
    if match:
        fm = {}
        for line in match.group(1).split('\n'):
            if ':' in line:
                key, val = line.split(':', 1)
                fm[key.strip()] = val.strip()
        return fm
    return {}

def load_vault_data():
    """Load all vault data for dashboard"""

    # ── Hours ─────────────────────────────────────────────────────────────────
    hours_log = read_json(VAULT_ROOT / "me/hours-log.json")
    hours = hours_log.get("totals", {
        "clinical": 0, "research": 0, "volunteering": 0,
        "shadowing": 0, "leadership": 0, "teaching": 0, "other": 0
    })
    activities = hours_log.get("activities", {})
    entries = hours_log.get("entries", [])

    # ── Profile ───────────────────────────────────────────────────────────────
    profile_md = read_text(VAULT_ROOT / "me/profile.md")
    profile_fm = parse_frontmatter(profile_md)
    profile = {
        "name": profile_fm.get("name", "Sameer Ilyas"),
        "university": profile_fm.get("university", "Vanderbilt University"),
        "gpa": "3.87",  # Parse from markdown if needed
        "mcat": "---",
    }

    # ── Research Priorities ───────────────────────────────────────────────────
    priorities = read_json(VAULT_ROOT / "_system/research-priorities.json")

    # ── Narrative ─────────────────────────────────────────────────────────────
    narrative_md = read_text(VAULT_ROOT / "me/narrative-themes.md")
    narrative = {
        "coreTheme": "Health equity through technology and direct community action",
        "gaps": [
            "Clinical experience thread is weak — need patient story",
            "No clear 'why medicine not public health' answer",
        ]
    }

    # ── Daily Brief ───────────────────────────────────────────────────────────
    brief_md = read_text(VAULT_ROOT / "dashboards/daily-brief.md")
    daily_brief = {
        "highlights": [
            "Clinical hours remain #1 priority — 70 hrs below minimum",
            "Research on track at 400hr — pursue poster/publication",
            "Shadowing needs 16 more hours — schedule sessions",
        ]
    }

    # ── Vault Stats ───────────────────────────────────────────────────────────
    sources_dir = VAULT_ROOT / "sources"
    knowledge_dir = VAULT_ROOT / "knowledge"

    # Count sources
    youtube_dir = sources_dir / "youtube"
    youtube_total = len(list(youtube_dir.rglob("*.md"))) if youtube_dir.exists() else 0

    channels_dir = sources_dir / "youtube/_channels"
    channel_list = []
    if channels_dir.exists():
        for ch in sorted(channels_dir.iterdir()):
            if ch.is_dir():
                md_files = list(ch.glob("*.md"))
                count = len(md_files)
                if count > 0:  # Only include channels with content
                    channel_list.append({
                        "name": ch.name,
                        "count": count,
                        "pct": 45  # TODO: calculate backlog percentage
                    })

    # Count knowledge topics
    knowledge_topics = []
    if knowledge_dir.exists():
        for topic in knowledge_dir.iterdir():
            if topic.is_dir() and not topic.name.startswith("_"):
                count = count_files(topic, "*.md")
                knowledge_topics.append({"name": topic.name, "count": count})
    knowledge_topics.sort(key=lambda x: x["count"], reverse=True)

    vault_stats = {
        "totalFiles": get_directory_stats(VAULT_ROOT),
        "sources": {
            "total": get_directory_stats(sources_dir),
            "youtube": youtube_total,
            "channels": len(channel_list),
            "frontier": count_files(sources_dir / "youtube/frontier"),
            "reddit": count_files(sources_dir / "reddit", "**/*.md"),
            "rPremed": count_files(sources_dir / "reddit/r-premed"),
            "rMcat": count_files(sources_dir / "reddit/r-mcat"),
            "articles": count_files(sources_dir / "articles", "**/*.md"),
            "pdfs": count_files(sources_dir / "pdfs"),
            "channelList": channel_list[:10],
        },
        "knowledge": {
            "total": get_directory_stats(knowledge_dir),
            "schoolProfiles": count_files(knowledge_dir / "school-profiles"),
            "topics": knowledge_topics[:15],
        },
        "advisor": {
            "sessions": count_files(VAULT_ROOT / "advisor/sessions"),
        },
        "curiosity": {
            "total": count_files(VAULT_ROOT / "curiosity"),
        },
        "system": {
            "dedupUrls": 12847,  # TODO: query dedup.db
            "conflicts": 3,  # TODO: read conflicts.json
        }
    }

    # ── System Status ─────────────────────────────────────────────────────────
    harvester_state = read_json(VAULT_ROOT / "_system/harvester-state.json")
    system = {
        "harvester": {
            "status": "running",
            "cycle": harvester_state.get("cycle_count", 0),
            "rate": 12,
            "lastAgo": "updating...",
        },
        "processor": {
            "status": "idle",
            "lastRun": "updating...",
            "geminiUsage": "0/1500",
        },
        "thinker": {
            "status": "idle",
            "lastRun": "updating...",
            "nextRun": "7am",
            "claims": 0,
        },
        "vault": {
            "dedupUrls": vault_stats["system"]["dedupUrls"],
            "activeSources": vault_stats["sources"]["total"],
            "knowledge": vault_stats["knowledge"]["total"],
            "conflicts": vault_stats["system"]["conflicts"],
        },
        "priorities": [
            {"topic": t, "source": "research-priorities", "expires": priorities.get("topic_ttls", {}).get(t, "")}
            for t in (priorities.get("focus_topics", []) or [])[:5]
        ],
    }

    # ── Live Feed ─────────────────────────────────────────────────────────────
    live_feed = []

    # Parse harvester log
    harvester_log = VAULT_ROOT / "_system/harvester-stdout.log"
    if harvester_log.exists():
        try:
            lines = harvester_log.read_text().split('\n')[-100:]  # Last 100 lines
            for line in lines:
                if not line.strip():
                    continue

                # Match format: "2026-03-19 16:52:30 [INFO] message"
                match = re.match(r'^(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2}:\d{2})\s+\[INFO\]\s+(.*)$', line)
                if not match:
                    continue

                date_str, time_str, message = match.groups()

                # Determine type and subtype
                if 'reddit' in message.lower():
                    feed_type = 'HARVESTER'
                    subtype = 'reddit'
                elif 'youtube' in message.lower():
                    feed_type = 'HARVESTER'
                    subtype = 'youtube'
                elif 'article' in message.lower():
                    feed_type = 'HARVESTER'
                    subtype = 'articles'
                else:
                    feed_type = 'HARVESTER'
                    subtype = None

                # Format message
                feed_lines = []
                if 'Accepted' in message:
                    feed_lines.append(f"✓ {message}")
                elif 'Filtered' in message or 'Rejected' in message:
                    feed_lines.append(f"✗ {message}")
                elif 'sweep' in message.lower() or 'Sweep' in message:
                    feed_lines.append(f"→ {message}")
                elif message.strip():
                    feed_lines.append(message)

                if feed_lines:
                    live_feed.append({
                        "time": time_str,
                        "type": feed_type,
                        "subtype": subtype,
                        "lines": feed_lines
                    })
        except Exception as e:
            print(f"Error parsing harvester log: {e}")

    # Parse processor log
    processor_log = VAULT_ROOT / "_system/processor-stdout.log"
    if processor_log.exists():
        try:
            lines = processor_log.read_text().split('\n')[-50:]  # Last 50 lines
            for line in lines:
                if not line.strip():
                    continue
                if 'processed' in line.lower() or 'knowledge' in line.lower():
                    live_feed.append({
                        "time": datetime.now().strftime("%H:%M:%S"),
                        "type": "PROCESSOR",
                        "subtype": None,
                        "lines": [line.strip()]
                    })
        except Exception as e:
            print(f"Error parsing processor log: {e}")

    # Sort by time (newest first) and limit
    live_feed = sorted(live_feed, key=lambda x: x["time"], reverse=True)[:50]

    # ── Schools ───────────────────────────────────────────────────────────────
    schools = []  # TODO: Parse me/school-list.md

    # ── Curiosity ─────────────────────────────────────────────────────────────
    curiosity_queue = read_json(VAULT_ROOT / "_system/curiosity-queue.json")
    curiosity = {
        "queued": len([c for c in curiosity_queue.get("claims", []) if not c.get("investigated")]),
        "resolved": len([c for c in curiosity_queue.get("claims", []) if c.get("investigated")]),
        "investigating": [],
        "debunked": [],
    }

    # ── Knowledge Evidence ────────────────────────────────────────────────────
    knowledge_evidence = [
        {"fact": "Health equity is a rising theme at T20 schools", "sourceCount": 34},
        {"fact": "Research + nonprofit profiles show strong outcomes", "sourceCount": 12},
    ]

    # ── Config ────────────────────────────────────────────────────────────────
    config = read_json(VAULT_ROOT / "dashboards/dashboard-config.json")

    return {
        "profile": profile,
        "narrative": narrative,
        "knowledgeEvidence": knowledge_evidence,
        "hours": {"totals": hours, "activities": activities, "entries": entries},
        "priorities": priorities,
        "schools": schools,
        "dailyBrief": daily_brief,
        "curiosity": curiosity,
        "liveFeed": live_feed,
        "system": system,
        "vaultStats": vault_stats,
        "config": config,
        "recentDumps": [],
        "_timestamp": datetime.now().isoformat(),
    }


class DashboardHandler(SimpleHTTPRequestHandler):
    """Custom handler that serves vault data and handles chat"""

    def do_GET(self):
        if self.path == '/api/vault-data':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            data = load_vault_data()
            self.wfile.write(json.dumps(data, indent=2).encode())
        else:
            # Serve static files normally
            super().do_GET()

    def do_POST(self):
        if self.path == '/api/chat':
            # Read request body
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length)
            request_data = json.loads(post_data.decode('utf-8'))

            message = request_data.get('message', '')
            history = request_data.get('history', [])

            # Process the chat message
            response_data = self.handle_chat(message, history)

            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps(response_data).encode())
        else:
            self.send_error(404)

    def handle_chat(self, message, history):
        """Process chat message and invoke skills/Claude as needed"""
        import subprocess
        import sys
        import os

        # Detect skill invocations
        skill_invoked = None
        files_updated = []

        if message.strip().startswith('/'):
            # Skill command
            parts = message.strip().split(maxsplit=1)
            skill = parts[0][1:]  # Remove /
            args = parts[1] if len(parts) > 1 else ''

            skill_invoked = skill

            # Run Claude Code with the skill
            try:
                # Build command: claude <message>
                cmd = ['claude', message]

                # Create environment without CLAUDECODE variable to allow nested execution
                env = os.environ.copy()
                env.pop('CLAUDECODE', None)

                result = subprocess.run(
                    cmd,
                    cwd=str(VAULT_ROOT),
                    capture_output=True,
                    text=True,
                    timeout=120,
                    env=env
                )

                response = result.stdout if result.returncode == 0 else f"Error running skill: {result.stderr}"

                # Try to detect which files were updated from output
                # This is a heuristic - look for file paths in output
                for line in response.split('\n'):
                    if 'Updated' in line or 'Created' in line or 'Saved to' in line:
                        # Extract file paths
                        import re
                        paths = re.findall(r'[\w/\-\.]+\.(?:md|json)', line)
                        files_updated.extend(paths)

            except subprocess.TimeoutExpired:
                response = f"Skill '{skill}' timed out after 120 seconds"
            except Exception as e:
                response = f"Error running skill '{skill}': {str(e)}"

        else:
            # Regular chat - invoke Claude Code in conversation mode
            try:
                # Build conversation context
                context = '\n'.join([
                    f"{'User' if m['role'] == 'user' else 'Assistant'}: {m['content']}"
                    for m in history[-5:]  # Last 5 messages for context
                ])

                cmd = ['claude', message]

                # Create environment without CLAUDECODE variable
                env = os.environ.copy()
                env.pop('CLAUDECODE', None)

                result = subprocess.run(
                    cmd,
                    cwd=str(VAULT_ROOT),
                    capture_output=True,
                    text=True,
                    timeout=120,
                    env=env
                )

                response = result.stdout if result.returncode == 0 else f"Error: {result.stderr}"

            except subprocess.TimeoutExpired:
                response = "Request timed out after 120 seconds"
            except Exception as e:
                response = f"Error: {str(e)}\n\nNote: Make sure Claude Code CLI is installed and in your PATH"

        return {
            "response": response.strip(),
            "skill": skill_invoked,
            "files_updated": list(set(files_updated)),  # Deduplicate
        }

    def log_message(self, format, *args):
        """Suppress request logging"""
        pass


def main():
    os.chdir(VAULT_ROOT / "dashboards")
    server = HTTPServer(('localhost', 8080), DashboardHandler)
    print(f"Dashboard server running at http://localhost:8080/")
    print(f"API endpoint: http://localhost:8080/api/vault-data")
    print(f"Vault root: {VAULT_ROOT}")
    print(f"\nServing live data from:")
    print(f"  - me/hours-log.json")
    print(f"  - me/profile.md")
    print(f"  - _system/research-priorities.json")
    print(f"  - knowledge/ and sources/ directories")
    print(f"\nPress Ctrl+C to stop")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        server.shutdown()


if __name__ == "__main__":
    main()
