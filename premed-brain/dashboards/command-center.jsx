/**
 * PreMed GigaBrain — Command Center Dashboard
 *
 * Bloomberg-terminal style mission control for medical school applications.
 * Reads from vault files, renders live data, self-evolves based on research priorities.
 *
 * Data sources:
 *   me/profile.md, me/hours-log.json, me/narrative-themes.md, me/school-list.md
 *   _system/research-priorities.json, _system/harvester-state.json
 *   _system/harvester-stdout.log, _system/processor-stdout.log
 *   _system/curiosity-queue.json, _system/conflicts.json, _system/dedup.db
 *   dashboards/daily-brief.md, dashboards/dashboard-config.json
 *   advisor/recommendations/latest.md, advisor/sessions/voice-dump-*.md
 *   knowledge/ and sources/ directory counts
 */

// Browser-compatible React component (no imports needed - React is global)

// ─── THEME ────────────────────────────────────────────────────────────────────
const T = {
  bg: '#0a0f1a',
  cardBg: '#111827',
  cardBorder: '#1e293b',
  green: '#10b981',
  amber: '#f59e0b',
  red: '#ef4444',
  blue: '#3b82f6',
  purple: '#8b5cf6',
  text: '#e2e8f0',
  textDim: '#94a3b8',
  textMuted: '#64748b',
  mono: "'JetBrains Mono', 'Fira Code', 'SF Mono', monospace",
  sans: "'Inter', -apple-system, system-ui, sans-serif",
};

// ─── STYLES ───────────────────────────────────────────────────────────────────
const styles = {
  root: {
    background: T.bg,
    color: T.text,
    fontFamily: T.sans,
    height: '100vh',
    display: 'flex',
    flexDirection: 'column',
  },
  header: {
    padding: '12px 20px',
    borderBottom: `1px solid ${T.cardBorder}`,
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    background: T.cardBg,
  },
  headerTitle: {
    fontFamily: T.mono,
    fontSize: 14,
    fontWeight: 700,
    letterSpacing: '0.1em',
    color: T.green,
  },
  headerMeta: {
    fontFamily: T.mono,
    fontSize: 11,
    color: T.textDim,
  },
  columns: {
    display: 'flex',
    flex: 1,
    overflow: 'hidden',
  },
  leftCol: {
    width: 280,
    minWidth: 280,
    borderRight: `1px solid ${T.cardBorder}`,
    overflowY: 'auto',
    minHeight: 0,
    padding: '8px 0',
  },
  centerCol: {
    flex: 1,
    display: 'flex',
    flexDirection: 'column',
    overflow: 'hidden',
  },
  centerContent: {
    flex: 1,
    minHeight: 0,
    overflowY: 'auto',
    padding: '12px 16px',
    display: 'flex',
    flexDirection: 'column',
    gap: 12,
  },
  rightCol: {
    width: 320,
    minWidth: 320,
    borderLeft: `1px solid ${T.cardBorder}`,
    display: 'flex',
    flexDirection: 'column',
  },
  card: {
    background: T.cardBg,
    border: `1px solid ${T.cardBorder}`,
    borderRadius: 6,
    overflow: 'hidden',
    flexShrink: 0,
  },
  cardHeader: {
    padding: '10px 14px',
    borderBottom: `1px solid ${T.cardBorder}`,
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  cardTitle: {
    fontFamily: T.mono,
    fontSize: 11,
    fontWeight: 700,
    letterSpacing: '0.08em',
    textTransform: 'uppercase',
    color: T.textDim,
  },
  cardBadge: {
    fontFamily: T.mono,
    fontSize: 10,
    padding: '2px 6px',
    borderRadius: 3,
    background: 'rgba(16, 185, 129, 0.15)',
    color: T.green,
  },
  cardBody: {
    padding: '10px 14px',
  },
  mono: {
    fontFamily: T.mono,
    fontSize: 12,
  },
  monoSm: {
    fontFamily: T.mono,
    fontSize: 11,
    color: T.textDim,
  },
};

// ─── UTILITY COMPONENTS ───────────────────────────────────────────────────────

function ProgressBar({ value, max, color = T.green, width = '100%' }) {
  const pct = max > 0 ? Math.min(100, Math.round((value / max) * 100)) : 0;
  const barColor = pct >= 100 ? T.green : pct >= 60 ? T.amber : T.red;
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8, width }}>
      <div style={{
        flex: 1, height: 6, background: 'rgba(255,255,255,0.06)',
        borderRadius: 3, overflow: 'hidden',
      }}>
        <div style={{
          width: `${pct}%`, height: '100%',
          background: color || barColor, borderRadius: 3,
          transition: 'width 0.3s ease',
        }} />
      </div>
      <span style={{ ...styles.monoSm, minWidth: 32, textAlign: 'right' }}>{pct}%</span>
    </div>
  );
}

function StatusDot({ status }) {
  const colors = { running: T.green, idle: T.textMuted, error: T.red, active: T.green };
  return (
    <span style={{
      display: 'inline-block', width: 6, height: 6, borderRadius: '50%',
      background: colors[status] || T.textMuted, marginRight: 6,
      boxShadow: status === 'running' || status === 'active'
        ? `0 0 6px ${colors[status]}` : 'none',
    }} />
  );
}

function Tag({ children, color = T.textDim }) {
  return (
    <span style={{
      fontFamily: T.mono, fontSize: 10, padding: '1px 5px',
      border: `1px solid ${color}33`, borderRadius: 3,
      color, background: `${color}11`,
    }}>{children}</span>
  );
}

function Divider() {
  return <div style={{ borderTop: `1px solid ${T.cardBorder}`, margin: '6px 0' }} />;
}

// ─── VAULT NAVIGATOR (LEFT COLUMN) ───────────────────────────────────────────

function TreeNode({ label, count, pct, children, defaultOpen = false, color }) {
  const [open, setOpen] = React.useState(defaultOpen);
  const [hover, setHover] = React.useState(false);
  const hasChildren = children && React.Children.count(children) > 0;

  return (
    <div>
      <div
        onClick={() => hasChildren && setOpen(!open)}
        onMouseEnter={() => setHover(true)}
        onMouseLeave={() => setHover(false)}
        style={{
          padding: '3px 12px 3px 8px',
          cursor: hasChildren ? 'pointer' : 'default',
          display: 'flex', alignItems: 'center', gap: 4,
          fontSize: 12, fontFamily: T.mono,
          color: hover ? T.green : (color || T.text),
          background: hover ? 'rgba(16,185,129,0.05)' : 'transparent',
          userSelect: 'none',
          transition: 'all 0.15s ease',
        }}
      >
        <span style={{ width: 14, textAlign: 'center', color: T.textMuted, fontSize: 10 }}>
          {hasChildren ? (open ? '▾' : '▸') : '·'}
        </span>
        <span style={{ flex: 1 }}>{label}</span>
        {count !== undefined && (
          <span style={{ color: T.textMuted, fontSize: 10 }}>({count})</span>
        )}
        {pct !== undefined && (
          <span style={{ color: T.textMuted, fontSize: 10 }}>{pct}%</span>
        )}
      </div>
      {open && hasChildren && (
        <div style={{ paddingLeft: 14 }}>{children}</div>
      )}
    </div>
  );
}

function VaultNavigator({ vaultStats }) {
  const s = vaultStats;
  return (
    <div>
      <div style={{
        ...styles.cardHeader, position: 'sticky', top: 0,
        background: T.cardBg, zIndex: 1,
      }}>
        <span style={styles.cardTitle}>Vault Navigator</span>
        <span style={styles.monoSm}>{s.totalFiles} files</span>
      </div>
      <TreeNode label="sources/" count={s.sources.total} defaultOpen>
        <TreeNode label="youtube/" count={s.sources.youtube}>
          <TreeNode label="_channels/" count={s.sources.channels}>
            {(s.sources.channelList || []).map(ch => (
              <TreeNode key={ch.name} label={ch.name + '/'} count={ch.count} pct={ch.pct} />
            ))}
          </TreeNode>
          <TreeNode label="frontier/" count={s.sources.frontier} />
        </TreeNode>
        <TreeNode label="reddit/" count={s.sources.reddit}>
          <TreeNode label="r-premed/" count={s.sources.rPremed} />
          <TreeNode label="r-mcat/" count={s.sources.rMcat} />
        </TreeNode>
        <TreeNode label="articles/" count={s.sources.articles} />
        <TreeNode label="pdfs/" count={s.sources.pdfs} />
      </TreeNode>
      <TreeNode label="knowledge/" count={s.knowledge.total} defaultOpen>
        {(s.knowledge.topics || []).map(t => (
          <TreeNode
            key={t.name}
            label={t.name + '/'}
            count={t.count}
            color={t.count > 10 ? T.green : t.count > 3 ? T.amber : T.red}
          />
        ))}
      </TreeNode>
      <TreeNode label="me/" defaultOpen>
        <TreeNode label="profile.md" />
        <TreeNode label="narrative-themes.md" />
        <TreeNode label="school-list.md" />
        <TreeNode label="hours-log.json" />
        <TreeNode label="network.md" />
      </TreeNode>
      <TreeNode label="advisor/">
        <TreeNode label="sessions/" count={s.advisor.sessions} />
        <TreeNode label="recommendations/" />
      </TreeNode>
      <TreeNode label="curiosity/" count={s.curiosity.total} />
      <TreeNode label="dashboards/" />
      <TreeNode label="_system/">
        <TreeNode label={`dedup.db (${s.system.dedupUrls} URLs)`} />
        <TreeNode label="research-priorities.json" />
        <TreeNode label={`conflicts.json (${s.system.conflicts} pending)`} />
      </TreeNode>
    </div>
  );
}

// ─── APPLICATION NARRATIVE HUB ────────────────────────────────────────────────

function NarrativeHub({ narrative, knowledgeEvidence }) {
  return (
    <div style={styles.card}>
      <div style={styles.cardHeader}>
        <span style={styles.cardTitle}>Application Narrative</span>
        <Tag color={T.blue}>theme v1</Tag>
      </div>
      <div style={styles.cardBody}>
        <div style={{ marginBottom: 12 }}>
          <div style={{ ...styles.monoSm, color: T.textMuted, marginBottom: 4 }}>CORE THEME</div>
          <div style={{ fontSize: 14, lineHeight: 1.5, color: T.text }}>
            {narrative.coreTheme || 'Health equity through technology and direct community action'}
          </div>
          <div style={{ ...styles.monoSm, marginTop: 4 }}>
            Source: me/narrative-themes.md
          </div>
        </div>

        <Divider />

        {/* Thread Map */}
        <div style={{ ...styles.monoSm, color: T.textMuted, marginBottom: 8 }}>THREAD MAP</div>
        <div style={{
          display: 'grid', gridTemplateColumns: '1fr 24px 1fr 24px 1fr',
          gap: '8px 4px', marginBottom: 12, alignItems: 'center',
        }}>
          {/* Row 1 */}
          <ThreadBox label="SaveSpots Narcan" color={T.green} star />
          <Arrow />
          <ThreadBox label="Patient Connection" color={T.amber} />
          <Arrow />
          <ThreadBox label="Medicine as systemic fix" color={T.blue} />
          {/* Row 2 */}
          <ThreadBox label="End No Sleep" color={T.green} />
          <Arrow />
          <ThreadBox label="Tech + Health" color={T.amber} />
          <Arrow />
          <ThreadBox label="AI-driven health equity" color={T.blue} />
          {/* Row 3 */}
          <ThreadBox label="VUMC Neuro Research" color={T.green} star />
          <Arrow />
          <ThreadBox label="Research rigor" color={T.amber} />
          <span />
          <span />
        </div>

        <Divider />

        {/* Supporting Evidence */}
        <div style={{ ...styles.monoSm, color: T.textMuted, marginBottom: 6 }}>
          SUPPORTING EVIDENCE FROM KNOWLEDGE BASE
        </div>
        {(knowledgeEvidence || []).map((ev, i) => (
          <div key={i} style={{ ...styles.monoSm, marginBottom: 4, paddingLeft: 8 }}>
            <span style={{ color: T.textMuted }}>•</span>{' '}
            <span style={{ color: T.text }}>{ev.fact}</span>{' '}
            <span style={{ color: T.textMuted }}>({ev.sourceCount} sources)</span>
          </div>
        ))}

        <Divider />

        {/* Narrative Gaps */}
        <div style={{ ...styles.monoSm, color: T.textMuted, marginBottom: 6 }}>NARRATIVE GAPS</div>
        {(narrative.gaps || []).map((gap, i) => (
          <div key={i} style={{ ...styles.monoSm, marginBottom: 4, paddingLeft: 8 }}>
            <span style={{ color: T.amber }}>⚠</span> {gap}
          </div>
        ))}
      </div>
    </div>
  );
}

function ThreadBox({ label, color, star }) {
  return (
    <div style={{
      border: `1px solid ${color}44`, borderRadius: 4,
      padding: '6px 8px', fontSize: 11, fontFamily: T.mono,
      color, background: `${color}0a`, textAlign: 'center',
    }}>
      {star && <span style={{ color: T.amber }}>★ </span>}{label}
    </div>
  );
}

function Arrow() {
  return <span style={{ textAlign: 'center', color: T.textMuted, fontSize: 12 }}>→</span>;
}

// ─── READINESS MATRIX ─────────────────────────────────────────────────────────

function ReadinessMatrix({ hours, profile }) {
  const metrics = [
    { label: 'GPA', current: profile.gpa || '3.87', target: '3.8+', pct: 97, source: 'profile' },
    { label: 'MCAT', current: '---', target: '515+', pct: 0, source: 'profile' },
    { label: 'Research', current: `${hours.research} hr`, target: '300+', pct: Math.min(100, Math.round(hours.research / 300 * 100)), source: 'hours-log' },
    { label: 'Clinical', current: `${hours.clinical} hr`, target: '150-200', pct: Math.round(hours.clinical / 180 * 100), source: 'hours-log' },
    { label: 'Volunteering', current: `${hours.volunteering} hr`, target: '150+', pct: Math.round(hours.volunteering / 150 * 100), source: 'hours-log' },
    { label: 'Shadowing', current: `${hours.shadowing} hr`, target: '40+', pct: Math.round(hours.shadowing / 40 * 100), source: 'hours-log' },
    { label: 'Leadership', current: '2 orgs', target: '1+', pct: 100, source: 'profile' },
    { label: 'PS Draft', current: 'none', target: 'final', pct: 0, source: '---' },
    { label: 'School List', current: '0/20', target: '15-20', pct: 0, source: '---' },
    { label: 'Letters', current: '0/3', target: '3-5', pct: 0, source: '---' },
  ];

  const overallScore = Math.round(metrics.reduce((sum, m) => sum + m.pct, 0) / metrics.length);

  return (
    <div style={styles.card}>
      <div style={styles.cardHeader}>
        <span style={styles.cardTitle}>Readiness Matrix</span>
        <span style={{
          ...styles.cardBadge,
          background: overallScore > 70 ? 'rgba(16,185,129,0.15)' : 'rgba(245,158,11,0.15)',
          color: overallScore > 70 ? T.green : T.amber,
        }}>
          Score: {overallScore}/100
        </span>
      </div>
      <div style={{ ...styles.cardBody, padding: '6px 14px' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse' }}>
          <thead>
            <tr style={{ ...styles.monoSm, color: T.textMuted, textAlign: 'left' }}>
              <th style={{ padding: '4px 0', fontWeight: 600, width: '22%' }}>METRIC</th>
              <th style={{ padding: '4px 0', fontWeight: 600, width: '18%' }}>CURRENT</th>
              <th style={{ padding: '4px 0', fontWeight: 600, width: '15%' }}>TARGET</th>
              <th style={{ padding: '4px 0', fontWeight: 600, width: '30%' }}>PROGRESS</th>
              <th style={{ padding: '4px 0', fontWeight: 600, width: '15%' }}>SOURCE</th>
            </tr>
          </thead>
          <tbody>
            {metrics.map(m => (
              <tr key={m.label} style={styles.monoSm}>
                <td style={{ padding: '4px 0', color: T.text }}>{m.label}</td>
                <td style={{ padding: '4px 0' }}>{m.current}</td>
                <td style={{ padding: '4px 0', color: T.textMuted }}>{m.target}</td>
                <td style={{ padding: '4px 0' }}>
                  <ProgressBar
                    value={m.pct} max={100}
                    color={m.pct >= 100 ? T.green : m.pct >= 60 ? T.amber : T.red}
                  />
                </td>
                <td style={{ padding: '4px 0', color: T.textMuted }}>{m.source}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <div style={{ ...styles.monoSm, color: T.textMuted, marginTop: 8, fontSize: 10 }}>
          Targets derived from: acceptance stories, school profiles, AAMC data (knowledge/admissions-strategy/)
        </div>

        {hours.clinical < 150 && (
          <div style={{
            marginTop: 8, padding: '6px 10px', borderRadius: 4,
            background: 'rgba(239,68,68,0.08)', border: `1px solid ${T.red}33`,
          }}>
            <span style={{ ...styles.monoSm, color: T.red }}>
              ▲ GAP ALERT: Clinical hours {150 - hours.clinical} below minimum target.
              Based on T20 acceptances: median was ~180 hrs
            </span>
          </div>
        )}
      </div>
    </div>
  );
}

// ─── DYNAMIC FOCUS PANEL ──────────────────────────────────────────────────────

function DynamicFocus({ priorities, dailyBrief }) {
  const activeTopic = priorities.focus_topics?.[0] || null;
  const ttl = activeTopic ? priorities.topic_ttls?.[activeTopic] : null;

  return (
    <div style={styles.card}>
      <div style={styles.cardHeader}>
        <span style={styles.cardTitle}>
          {activeTopic
            ? `Focused: ${activeTopic}`
            : 'Daily Intelligence'}
        </span>
        {ttl && <Tag color={T.amber}>expires {ttl}</Tag>}
        {!activeTopic && <Tag color={T.textMuted}>no active focus</Tag>}
      </div>
      <div style={styles.cardBody}>
        {activeTopic ? (
          <>
            <div style={{ ...styles.monoSm, color: T.textMuted, marginBottom: 6 }}>
              {activeTopic === 'clinical experience'
                ? 'FOCUSED: Clinical Experience (mentioned in advisor session, boosted)'
                : `FOCUSED: ${activeTopic} (from research priorities)`}
            </div>

            {/* Active search queries for this focus */}
            <div style={{ ...styles.monoSm, color: T.textMuted, marginTop: 8, marginBottom: 4 }}>
              HARVESTER SEARCHING:
            </div>
            {(priorities.focus_queries || []).slice(0, 5).map((q, i) => (
              <div key={i} style={{ ...styles.monoSm, paddingLeft: 8, marginBottom: 2 }}>
                <span style={{ color: T.blue }}>→</span> "{q}"
              </div>
            ))}
            {(priorities.focus_queries || []).length > 5 && (
              <div style={{ ...styles.monoSm, paddingLeft: 8, color: T.textMuted }}>
                +{priorities.focus_queries.length - 5} more queries
              </div>
            )}

            {/* Recent concerns */}
            {priorities.recent_concerns?.length > 0 && (
              <>
                <div style={{ ...styles.monoSm, color: T.textMuted, marginTop: 8, marginBottom: 4 }}>
                  RECENT CONCERNS:
                </div>
                {priorities.recent_concerns.map((c, i) => (
                  <div key={i} style={{ ...styles.monoSm, paddingLeft: 8, marginBottom: 2 }}>
                    <span style={{ color: T.amber }}>⚠</span> {c}
                  </div>
                ))}
              </>
            )}

            {/* Detected gaps */}
            {priorities.auto_detected_gaps?.length > 0 && (
              <>
                <div style={{ ...styles.monoSm, color: T.textMuted, marginTop: 8, marginBottom: 4 }}>
                  SYSTEM-DETECTED GAPS:
                </div>
                {priorities.auto_detected_gaps.map((g, i) => (
                  <div key={i} style={{ ...styles.monoSm, paddingLeft: 8, marginBottom: 2 }}>
                    <span style={{ color: T.red }}>●</span> {g}
                  </div>
                ))}
              </>
            )}
          </>
        ) : (
          <>
            <div style={{ ...styles.monoSm, color: T.textMuted, marginBottom: 6 }}>
              DEFAULT: Daily Intelligence (no active focus topics)
            </div>
            {(dailyBrief.highlights || []).map((h, i) => (
              <div key={i} style={{ ...styles.monoSm, marginBottom: 4, paddingLeft: 8 }}>
                <span style={{ color: T.green }}>▸</span> {h}
              </div>
            ))}
          </>
        )}
      </div>
    </div>
  );
}

// ─── HOURS TRACKER ────────────────────────────────────────────────────────────

function HoursTracker({ hours, activities, entries }) {
  const categories = [
    { key: 'clinical', label: 'Clinical', target: 180, targetLabel: '150-200' },
    { key: 'research', label: 'Research', target: 300, targetLabel: '300+' },
    { key: 'volunteering', label: 'Volunteer', target: 150, targetLabel: '150+' },
    { key: 'shadowing', label: 'Shadowing', target: 40, targetLabel: '40+' },
  ];

  const total = Object.values(hours).reduce((s, v) => s + v, 0);

  return (
    <div style={styles.card}>
      <div style={styles.cardHeader}>
        <span style={styles.cardTitle}>Experience Log</span>
        <span style={styles.cardBadge}>Total: {total} hours</span>
      </div>
      <div style={styles.cardBody}>
        {categories.map(cat => {
          const val = hours[cat.key] || 0;
          const pct = Math.round((val / cat.target) * 100);
          const status = pct >= 100
            ? { icon: '✓', text: 'ABOVE TARGET', color: T.green }
            : pct >= 75
            ? { icon: '→', text: `${Math.round(cat.target - val)} hrs to go`, color: T.amber }
            : { icon: '⚠', text: 'BELOW TARGET', color: T.red };
          const catActivities = activities[cat.key] || [];

          return (
            <div key={cat.key} style={{ marginBottom: 10 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 4 }}>
                <span style={{ ...styles.mono, color: T.text, width: 80 }}>{cat.label}</span>
                <div style={{ flex: 1 }}>
                  <ProgressBar
                    value={val} max={cat.target}
                    color={status.color}
                  />
                </div>
                <span style={{ ...styles.monoSm, color: T.textMuted, minWidth: 60, textAlign: 'right' }}>
                  {val}/{cat.targetLabel}
                </span>
                <span style={{ ...styles.monoSm, color: status.color, minWidth: 100, textAlign: 'right' }}>
                  {status.icon} {status.text}
                </span>
              </div>
              {catActivities.length > 0 ? (
                catActivities.map((act, i) => (
                  <div key={i} style={{ ...styles.monoSm, paddingLeft: 24, marginBottom: 2 }}>
                    <span style={{ color: T.textMuted }}>└</span>{' '}
                    {act.most_meaningful && <span style={{ color: T.amber }}>★ </span>}
                    {act.name} — {act.total_hours}hr
                    {act.organization && <span style={{ color: T.textMuted }}> ({act.organization})</span>}
                  </div>
                ))
              ) : (
                <div style={{ ...styles.monoSm, paddingLeft: 24, color: T.textMuted }}>
                  └ [no activities logged — run /log-hours]
                </div>
              )}
            </div>
          );
        })}

        {/* Leadership special case */}
        <div style={{ marginBottom: 10 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 4 }}>
            <span style={{ ...styles.mono, color: T.text, width: 80 }}>Leadership</span>
            <div style={{ flex: 1 }}>
              <ProgressBar value={100} max={100} color={T.green} />
            </div>
            <span style={{ ...styles.monoSm, color: T.textMuted, minWidth: 60, textAlign: 'right' }}>
              {(activities.leadership || []).length} orgs
            </span>
            <span style={{ ...styles.monoSm, color: T.green, minWidth: 100, textAlign: 'right' }}>
              ✓ STRONG
            </span>
          </div>
          {(activities.leadership || []).map((act, i) => (
            <div key={i} style={{ ...styles.monoSm, paddingLeft: 24, marginBottom: 2 }}>
              <span style={{ color: T.textMuted }}>└</span>{' '}
              {act.most_meaningful && <span style={{ color: T.amber }}>★ </span>}
              {act.name}
              {act.organization && <span style={{ color: T.textMuted }}> ({act.organization})</span>}
            </div>
          ))}
        </div>

        <Divider />

        {/* Recent entries */}
        <div style={{ ...styles.monoSm, color: T.textMuted, marginBottom: 4 }}>RECENT ENTRIES</div>
        {entries.length > 0 ? (
          entries.slice(-5).reverse().map((e, i) => (
            <div key={i} style={{ ...styles.monoSm, display: 'flex', gap: 8, marginBottom: 2 }}>
              <span style={{ color: T.textMuted, minWidth: 65 }}>{e.date}</span>
              <span style={{ color: T.text, minWidth: 65 }}>{e.category}</span>
              <span style={{ color: T.text, minWidth: 30 }}>{e.hours}hr</span>
              <span style={{ color: T.textDim, flex: 1 }}>{e.activity}</span>
            </div>
          ))
        ) : (
          <div style={{ ...styles.monoSm, color: T.textMuted }}>
            No entries yet — use /log-hours to start tracking
          </div>
        )}

        <div style={{ ...styles.monoSm, color: T.textMuted, marginTop: 6, fontSize: 10 }}>
          Targets from: acceptance stories, AAMC data, consultant recs
          | Ref: knowledge/clinical-hours/
        </div>
      </div>
    </div>
  );
}

// ─── SCHOOL INTELLIGENCE ──────────────────────────────────────────────────────

function SchoolIntel({ schools, profileCount }) {
  return (
    <div style={styles.card}>
      <div style={styles.cardHeader}>
        <span style={styles.cardTitle}>School Intel</span>
        <span style={styles.monoSm}>{profileCount} profiles | {schools.length} on list</span>
      </div>
      <div style={styles.cardBody}>
        {schools.length > 0 ? (
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead>
              <tr style={{ ...styles.monoSm, color: T.textMuted, textAlign: 'left' }}>
                <th style={{ padding: '3px 0' }}>SCHOOL</th>
                <th style={{ padding: '3px 0' }}>FIT</th>
                <th style={{ padding: '3px 0' }}>MCAT</th>
                <th style={{ padding: '3px 0' }}>SOURCES</th>
              </tr>
            </thead>
            <tbody>
              {schools.map((s, i) => (
                <tr key={i} style={styles.monoSm}>
                  <td style={{ padding: '3px 0', color: T.text }}>{s.name}</td>
                  <td style={{ padding: '3px 0', color: T.green }}>{s.fit}</td>
                  <td style={{ padding: '3px 0' }}>{s.mcat}</td>
                  <td style={{ padding: '3px 0', color: T.textMuted }}>{s.sources} srcs</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <div style={{ ...styles.monoSm, color: T.textMuted }}>
            No schools on list yet — {profileCount} profiles available in knowledge/school-profiles/
          </div>
        )}
        <div style={{ ...styles.monoSm, color: T.textMuted, marginTop: 6, fontSize: 10 }}>
          FIT = research emphasis × health equity mission × diverse background value × stat competitiveness
        </div>
      </div>
    </div>
  );
}

// ─── CURIOSITY ENGINE ─────────────────────────────────────────────────────────

function CuriosityEngine({ queued, resolved, investigating, debunked }) {
  return (
    <div style={styles.card}>
      <div style={styles.cardHeader}>
        <span style={styles.cardTitle}>Curiosity Engine</span>
        <span style={styles.monoSm}>{queued} queued | {resolved} resolved</span>
      </div>
      <div style={styles.cardBody}>
        {investigating.length > 0 && (
          <>
            <div style={{ ...styles.monoSm, color: T.textMuted, marginBottom: 4 }}>INVESTIGATING</div>
            {investigating.map((item, i) => (
              <div key={i} style={{ ...styles.monoSm, marginBottom: 6, paddingLeft: 8 }}>
                <span style={{ color: T.blue }}>🔍</span> "{item.claim}"
                <div style={{ paddingLeft: 16, color: T.textMuted, fontSize: 10 }}>
                  Score: {item.score} | {item.searches} sub-searches
                </div>
              </div>
            ))}
          </>
        )}
        {debunked.length > 0 && (
          <>
            <div style={{ ...styles.monoSm, color: T.textMuted, marginBottom: 4 }}>RECENTLY RESOLVED</div>
            {debunked.slice(0, 3).map((item, i) => (
              <div key={i} style={{ ...styles.monoSm, marginBottom: 4, paddingLeft: 8 }}>
                <span style={{ color: item.verified ? T.green : T.red }}>
                  {item.verified ? '✅' : '❌'}
                </span>{' '}
                "{item.claim}"
                <div style={{ paddingLeft: 16, color: T.textMuted, fontSize: 10 }}>
                  {item.verdict}
                </div>
              </div>
            ))}
          </>
        )}
        {investigating.length === 0 && debunked.length === 0 && (
          <div style={{ ...styles.monoSm, color: T.textMuted }}>
            Curiosity engine idle — run /daily-research to trigger
          </div>
        )}
      </div>
    </div>
  );
}

// ─── LIVE FEED (RIGHT COLUMN TOP) ─────────────────────────────────────────────

function LiveFeed({ entries }) {
  return (
    <div style={{ flex: 6, overflowY: 'auto', borderBottom: `1px solid ${T.cardBorder}` }}>
      <div style={{
        ...styles.cardHeader, position: 'sticky', top: 0,
        background: T.cardBg, zIndex: 1,
      }}>
        <span style={styles.cardTitle}>Live Feed</span>
        <span style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
          <StatusDot status={entries.length > 0 ? 'active' : 'idle'} />
          <span style={styles.monoSm}>
            {entries.length > 0 ? 'ACTIVE' : 'IDLE'}
          </span>
        </span>
      </div>
      <div style={{ padding: '4px 0' }}>
        {entries.length > 0 ? (
          entries.map((entry, i) => (
            <div
              key={i}
              style={{
                padding: '4px 12px', fontSize: 11, fontFamily: T.mono,
                borderBottom: `1px solid ${T.cardBorder}09`,
              }}
              onMouseEnter={e => e.currentTarget.style.background = 'rgba(255,255,255,0.02)'}
              onMouseLeave={e => e.currentTarget.style.background = 'transparent'}
            >
              <span style={{ color: T.textMuted }}>{entry.time} </span>
              <span style={{ color: typeColor(entry.type) }}>{entry.type} </span>
              {entry.subtype && (
                <span style={{ color: T.textMuted }}>[{entry.subtype}] </span>
              )}
              <br />
              {entry.lines.map((line, j) => (
                <div key={j} style={{ paddingLeft: 10, color: lineColor(line) }}>
                  {line}
                </div>
              ))}
            </div>
          ))
        ) : (
          <div style={{ padding: '20px 14px', ...styles.monoSm, color: T.textMuted, textAlign: 'center' }}>
            Awaiting feed data...<br />
            System logs will appear here when<br />
            harvester/processor/thinker run
          </div>
        )}
      </div>
    </div>
  );
}

function typeColor(type) {
  const map = { HARVESTER: T.blue, PROCESSOR: T.purple, THINKER: T.green, ERROR: T.red };
  return map[type] || T.text;
}

function lineColor(line) {
  if (line.startsWith('✓')) return T.green;
  if (line.startsWith('✗') || line.startsWith('×')) return T.red;
  if (line.startsWith('→')) return T.amber;
  return T.textDim;
}

// ─── SYSTEM STATUS (RIGHT COLUMN BOTTOM) ──────────────────────────────────────

function SystemStatus({ system }) {
  return (
    <div style={{ flex: 4, overflowY: 'auto' }}>
      <div style={{
        ...styles.cardHeader, position: 'sticky', top: 0,
        background: T.cardBg, zIndex: 1,
      }}>
        <span style={styles.cardTitle}>System Status</span>
      </div>
      <div style={{ padding: '8px 14px' }}>
        {/* Harvester */}
        <div style={{ marginBottom: 10 }}>
          <div style={{ ...styles.monoSm, display: 'flex', alignItems: 'center', marginBottom: 4 }}>
            <StatusDot status={system.harvester.status} />
            <span style={{ color: T.text }}>HARVESTER</span>
            <span style={{ marginLeft: 'auto', color: statusColor(system.harvester.status) }}>
              {system.harvester.status.toUpperCase()}
            </span>
          </div>
          <div style={{ ...styles.monoSm, paddingLeft: 12, fontSize: 10 }}>
            Cycle: #{system.harvester.cycle} | Rate: ~{system.harvester.rate} src/hr | Last: {system.harvester.lastAgo}
          </div>
        </div>

        {/* Processor */}
        <div style={{ marginBottom: 10 }}>
          <div style={{ ...styles.monoSm, display: 'flex', alignItems: 'center', marginBottom: 4 }}>
            <StatusDot status={system.processor.status} />
            <span style={{ color: T.text }}>PROCESSOR</span>
            <span style={{ marginLeft: 'auto', color: statusColor(system.processor.status) }}>
              {system.processor.status.toUpperCase()}
            </span>
          </div>
          <div style={{ ...styles.monoSm, paddingLeft: 12, fontSize: 10 }}>
            Last: {system.processor.lastRun} | Gemini: {system.processor.geminiUsage}
          </div>
        </div>

        {/* Thinker */}
        <div style={{ marginBottom: 10 }}>
          <div style={{ ...styles.monoSm, display: 'flex', alignItems: 'center', marginBottom: 4 }}>
            <StatusDot status={system.thinker.status} />
            <span style={{ color: T.text }}>THINKER</span>
            <span style={{ marginLeft: 'auto', color: statusColor(system.thinker.status) }}>
              {system.thinker.status.toUpperCase()}
              {system.thinker.nextRun && ` (next: ${system.thinker.nextRun})`}
            </span>
          </div>
          <div style={{ ...styles.monoSm, paddingLeft: 12, fontSize: 10 }}>
            Last: {system.thinker.lastRun} | Claims: {system.thinker.claims} resolved
          </div>
        </div>

        <Divider />

        {/* Vault Health */}
        <div style={{ ...styles.monoSm, color: T.textMuted, marginBottom: 6 }}>VAULT HEALTH</div>
        <div style={{ ...styles.monoSm, fontSize: 10 }}>
          <div>dedup.db: {system.vault.dedupUrls} URLs</div>
          <div>Active sources: {system.vault.activeSources}</div>
          <div>Knowledge: {system.vault.knowledge} entries</div>
          <div>Conflicts: {system.vault.conflicts} pending</div>
        </div>

        <Divider />

        {/* Research Priorities */}
        <div style={{ ...styles.monoSm, color: T.textMuted, marginBottom: 6 }}>RESEARCH PRIORITIES</div>
        {(system.priorities || []).map((p, i) => (
          <div key={i} style={{ ...styles.monoSm, fontSize: 10, marginBottom: 2 }}>
            <span style={{ color: T.blue }}>→</span> {p.topic}
            <span style={{ color: T.textMuted }}> ({p.source})</span>
            {p.expires && <span style={{ color: T.textMuted }}> exp: {p.expires}</span>}
          </div>
        ))}

        <Divider />

        {/* Cost */}
        <div style={{ ...styles.monoSm, color: T.textMuted, marginBottom: 4 }}>COST TODAY</div>
        <div style={{ ...styles.monoSm, fontSize: 10 }}>
          <div>Ollama: $0.00 (local)</div>
          <div>Gemini: $0.00 (free tier)</div>
          <div style={{ color: T.green, marginTop: 2 }}>Total: $0.00</div>
        </div>
      </div>
    </div>
  );
}

function statusColor(status) {
  const map = { running: T.green, idle: T.textMuted, error: T.red };
  return map[status] || T.textMuted;
}

// ─── LAYOUT WEIGHT CALCULATION ────────────────────────────────────────────────

function calculateLayoutWeights(researchPriorities, recentVoiceDumps, config) {
  const weights = { ...config.section_weights };
  const topicMap = config.topic_section_map || {};
  const boostMultiplier = config.focus_boost_multiplier || 2.0;

  // Boost sections based on active focus topics
  const focusTopics = researchPriorities.focus_topics || [];
  for (const topic of focusTopics) {
    const normalizedTopic = topic.toLowerCase().replace(/[\s-]+/g, '-');
    // Check direct match first
    if (topicMap[normalizedTopic]) {
      weights[topicMap[normalizedTopic]] = (weights[topicMap[normalizedTopic]] || 1) * boostMultiplier;
    }
    // Check partial match
    for (const [key, section] of Object.entries(topicMap)) {
      if (normalizedTopic.includes(key) || key.includes(normalizedTopic)) {
        weights[section] = (weights[section] || 1) * boostMultiplier;
      }
    }
  }

  // Recency weighting from voice dumps
  const now = Date.now();
  const dayMs = 86400000;
  for (const dump of (recentVoiceDumps || [])) {
    const dumpDate = new Date(dump.date).getTime();
    const age = now - dumpDate;
    const recencyWeight = age < dayMs ? 3.0 : age < 7 * dayMs ? 2.0 : 1.0;
    for (const topic of (dump.topics || [])) {
      if (topicMap[topic]) {
        weights[topicMap[topic]] = (weights[topicMap[topic]] || 1) * (1 + recencyWeight * 0.2);
      }
    }
  }

  // Check for emergent sections
  const emergent = {};
  if (focusTopics.some(t => t.toLowerCase().includes('mcat'))) {
    emergent.mcat_command = true;
  }
  if (focusTopics.some(t => t.toLowerCase().includes('secondary') || t.toLowerCase().includes('secondaries'))) {
    emergent.secondaries_tracker = true;
  }
  if (focusTopics.some(t => t.toLowerCase().includes('interview') || t.toLowerCase().includes('mmi'))) {
    emergent.interview_prep = true;
  }

  // Normalize weights to sum to a fixed total
  const total = Object.values(weights).reduce((s, v) => s + v, 0);
  const normalized = {};
  for (const [key, val] of Object.entries(weights)) {
    normalized[key] = val / total;
  }

  return { weights: normalized, emergent };
}

// ─── CHAT INTERFACE ───────────────────────────────────────────────────────────

function ChatPanel({ expanded, onToggle }) {
  const [messages, setMessages] = React.useState([]);
  const [input, setInput] = React.useState('');
  const [sending, setSending] = React.useState(false);
  const messagesEndRef = React.useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  React.useEffect(scrollToBottom, [messages]);

  const sendMessage = async () => {
    if (!input.trim() || sending) return;

    const userMsg = { role: 'user', content: input, timestamp: new Date().toLocaleTimeString() };
    setMessages(prev => [...prev, userMsg]);
    setInput('');
    setSending(true);

    try {
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: input, history: messages }),
      });

      if (response.ok) {
        const data = await response.json();
        const assistantMsg = {
          role: 'assistant',
          content: data.response,
          timestamp: new Date().toLocaleTimeString(),
          skill: data.skill,
          filesUpdated: data.files_updated,
        };
        setMessages(prev => [...prev, assistantMsg]);

        // Trigger dashboard refresh if files were updated
        if (data.files_updated && data.files_updated.length > 0) {
          setTimeout(() => window.location.reload(), 1000);
        }
      } else {
        setMessages(prev => [...prev, {
          role: 'error',
          content: 'Failed to send message. Check that the server is running.',
          timestamp: new Date().toLocaleTimeString(),
        }]);
      }
    } catch (err) {
      setMessages(prev => [...prev, {
        role: 'error',
        content: `Error: ${err.message}`,
        timestamp: new Date().toLocaleTimeString(),
      }]);
    } finally {
      setSending(false);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  if (!expanded) {
    return (
      <div
        onClick={onToggle}
        style={{
          ...styles.card,
          cursor: 'pointer',
          padding: '12px 16px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <span style={{ fontSize: 16 }}>💬</span>
          <span style={{ ...styles.cardTitle, textTransform: 'none', fontSize: 13 }}>
            Advisor Chat — Voice Dump, Sync Context, System Updates
          </span>
        </div>
        <span style={{ ...styles.monoSm, color: T.green }}>Click to open</span>
      </div>
    );
  }

  return (
    <div style={{ ...styles.card, display: 'flex', flexDirection: 'column', height: 500 }}>
      <div style={{
        ...styles.cardHeader,
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
      }}>
        <span style={styles.cardTitle}>Advisor Chat</span>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          <Tag color={T.green}>Live</Tag>
          <button
            onClick={onToggle}
            style={{
              background: 'none',
              border: 'none',
              color: T.textMuted,
              cursor: 'pointer',
              fontSize: 18,
              padding: 0,
            }}
          >×</button>
        </div>
      </div>

      {/* Messages */}
      <div style={{
        flex: 1,
        overflowY: 'auto',
        padding: '12px 14px',
        background: 'rgba(0,0,0,0.2)',
      }}>
        {messages.length === 0 && (
          <div style={{ ...styles.monoSm, color: T.textMuted, textAlign: 'center', marginTop: 40 }}>
            <div style={{ marginBottom: 12, fontSize: 24 }}>💬</div>
            <div>Start a conversation with your advisor</div>
            <div style={{ marginTop: 8, fontSize: 10 }}>
              Try: "/advisor", "/voice-dump", "/sync-context", or just ask a question
            </div>
          </div>
        )}
        {messages.map((msg, i) => (
          <div
            key={i}
            style={{
              marginBottom: 12,
              padding: '8px 12px',
              borderRadius: 6,
              background: msg.role === 'user'
                ? 'rgba(16,185,129,0.1)'
                : msg.role === 'error'
                ? 'rgba(239,68,68,0.1)'
                : 'rgba(59,130,246,0.1)',
              borderLeft: `3px solid ${
                msg.role === 'user' ? T.green : msg.role === 'error' ? T.red : T.blue
              }`,
            }}
          >
            <div style={{
              ...styles.monoSm,
              color: T.textMuted,
              marginBottom: 4,
              display: 'flex',
              justifyContent: 'space-between',
            }}>
              <span>{msg.role === 'user' ? 'You' : msg.role === 'error' ? 'Error' : 'Advisor'}</span>
              <span>{msg.timestamp}</span>
            </div>
            <div style={{
              fontSize: 13,
              lineHeight: 1.5,
              whiteSpace: 'pre-wrap',
              color: T.text,
            }}>
              {msg.content}
            </div>
            {msg.skill && (
              <div style={{ ...styles.monoSm, color: T.amber, marginTop: 4 }}>
                Skill invoked: {msg.skill}
              </div>
            )}
            {msg.filesUpdated && msg.filesUpdated.length > 0 && (
              <div style={{ ...styles.monoSm, color: T.green, marginTop: 4 }}>
                Updated: {msg.filesUpdated.join(', ')}
              </div>
            )}
          </div>
        ))}
        <div ref={messagesEndRef} />
      </div>

      {/* Input */}
      <div style={{
        padding: 12,
        borderTop: `1px solid ${T.cardBorder}`,
        display: 'flex',
        gap: 8,
      }}>
        <textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Ask advisor, /voice-dump, /sync-context, or make updates..."
          disabled={sending}
          style={{
            flex: 1,
            background: 'rgba(0,0,0,0.3)',
            border: `1px solid ${T.cardBorder}`,
            borderRadius: 4,
            padding: 8,
            color: T.text,
            fontFamily: T.sans,
            fontSize: 13,
            resize: 'none',
            minHeight: 60,
          }}
        />
        <button
          onClick={sendMessage}
          disabled={!input.trim() || sending}
          style={{
            background: input.trim() && !sending ? T.green : T.cardBorder,
            border: 'none',
            borderRadius: 4,
            padding: '0 16px',
            color: T.bg,
            fontFamily: T.mono,
            fontSize: 12,
            fontWeight: 700,
            cursor: input.trim() && !sending ? 'pointer' : 'not-allowed',
            opacity: input.trim() && !sending ? 1 : 0.5,
          }}
        >
          {sending ? 'SENDING...' : 'SEND'}
        </button>
      </div>
    </div>
  );
}

// ─── MAIN DASHBOARD ───────────────────────────────────────────────────────────

function CommandCenter() {
  // ── State ─────────────────────────────────────────────────────────────────
  const [data, setData] = React.useState(null);
  const [loading, setLoading] = React.useState(true);
  const [lastRefresh, setLastRefresh] = React.useState(null);
  const [chatExpanded, setChatExpanded] = React.useState(false);

  // ── Data loading ──────────────────────────────────────────────────────────
  // In production, this would read vault files via Obsidian API or a local server.
  // For now, initialize with default data and expose window.refreshDashboard()
  // for external updates.

  const loadData = React.useCallback(async () => {
    try {
      // Try to fetch from API endpoint
      const response = await fetch('/api/vault-data');
      if (response.ok) {
        const vaultData = await response.json();
        setData(vaultData);
        setLoading(false);
        setLastRefresh(new Date());
        return;
      }
    } catch (err) {
      console.log('API fetch failed, using default data:', err.message);
    }

    // Fallback: use window.__VAULT_DATA__ or default data
    if (window.__VAULT_DATA__) {
      setData(window.__VAULT_DATA__);
    } else {
      setData(getDefaultData());
    }
    setLoading(false);
    setLastRefresh(new Date());
  }, []);

  React.useEffect(() => {
    loadData();
    // Expose refresh function globally for external updates
    window.refreshDashboard = (newData) => {
      setData(prev => ({ ...prev, ...newData }));
      setLastRefresh(new Date());
    };
    // Auto-refresh every 60s if data loader is available
    const interval = setInterval(() => {
      if (window.__VAULT_DATA__) loadData();
    }, 60000);
    return () => clearInterval(interval);
  }, [loadData]);

  // ── Layout weights ────────────────────────────────────────────────────────
  const layoutInfo = React.useMemo(() => {
    if (!data) return { weights: {}, emergent: {} };
    return calculateLayoutWeights(
      data.priorities || {},
      data.recentDumps || [],
      data.config || { section_weights: {}, topic_section_map: {}, focus_boost_multiplier: 2 }
    );
  }, [data]);

  if (loading) {
    return (
      <div style={{ ...styles.root, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <div style={{ textAlign: 'center' }}>
          <div style={{ ...styles.mono, color: T.green, fontSize: 16, marginBottom: 8 }}>
            PREMED GIGABRAIN
          </div>
          <div style={{ ...styles.monoSm, color: T.textMuted }}>Loading vault data...</div>
        </div>
      </div>
    );
  }

  return (
    <div style={styles.root}>
      {/* Header */}
      <div style={styles.header}>
        <span style={styles.headerTitle}>PREMED GIGABRAIN — COMMAND CENTER</span>
        <span style={styles.headerMeta}>
          {data.profile?.name || 'Sameer Ilyas'} | {data.profile?.university || 'Vanderbilt'}
          {lastRefresh && ` | refreshed ${lastRefresh.toLocaleTimeString()}`}
        </span>
      </div>

      {/* 3-Column Layout */}
      <div style={styles.columns}>
        {/* LEFT: Vault Navigator */}
        <div style={styles.leftCol}>
          <VaultNavigator vaultStats={data.vaultStats} />
        </div>

        {/* CENTER: The Brain */}
        <div style={styles.centerCol}>
          <div style={styles.centerContent}>
            <NarrativeHub
            narrative={data.narrative}
            knowledgeEvidence={data.knowledgeEvidence}
          />
          <ReadinessMatrix hours={data.hours.totals} profile={data.profile} />
          <DynamicFocus priorities={data.priorities} dailyBrief={data.dailyBrief} />
          <HoursTracker
            hours={data.hours.totals}
            activities={data.hours.activities}
            entries={data.hours.entries}
          />
          <SchoolIntel
            schools={data.schools}
            profileCount={data.vaultStats.knowledge.schoolProfiles || 0}
          />
          <CuriosityEngine
            queued={data.curiosity.queued}
            resolved={data.curiosity.resolved}
            investigating={data.curiosity.investigating}
            debunked={data.curiosity.debunked}
          />

          {/* Emergent sections */}
          {layoutInfo.emergent.mcat_command && (
            <div style={styles.card}>
              <div style={styles.cardHeader}>
                <span style={styles.cardTitle}>MCAT Command</span>
                <Tag color={T.blue}>emergent section</Tag>
              </div>
              <div style={styles.cardBody}>
                <div style={styles.monoSm}>
                  MCAT detected in focus topics. This section will expand with study plans,
                  score data, and timeline when MCAT prep begins.
                </div>
              </div>
            </div>
          )}
          </div>

          {/* Chat Panel - Sticky at bottom */}
          <div style={{ borderTop: `1px solid ${T.cardBorder}` }}>
            <ChatPanel expanded={chatExpanded} onToggle={() => setChatExpanded(!chatExpanded)} />
          </div>
        </div>

        {/* RIGHT: Live Feed + System Status */}
        <div style={styles.rightCol}>
          <LiveFeed entries={data.liveFeed} />
          <SystemStatus system={data.system} />
        </div>
      </div>
    </div>
  );
}

// ─── DEFAULT DATA (from current vault state) ──────────────────────────────────

function getDefaultData() {
  return {
    profile: {
      name: 'Sameer Ilyas',
      university: 'Vanderbilt University',
      gpa: '3.87',
      mcat: '---',
    },
    narrative: {
      coreTheme: 'Health equity through technology and direct community action',
      gaps: [
        'Clinical experience thread is weak — need a patient story that connects SaveSpots → bedside care',
        'No clear "why medicine and not public health" answer — knowledge base has sources on this distinction',
      ],
    },
    knowledgeEvidence: [
      { fact: 'Health equity is a rising secondary essay theme at T20 schools', sourceCount: 34 },
      { fact: 'Accepted applicants with research + nonprofit profiles show strong outcomes', sourceCount: 12 },
      { fact: 'Nonprofit founders have a built-in "most meaningful" story (Shemmassian)', sourceCount: 3 },
    ],
    hours: {
      totals: { clinical: 80, research: 400, volunteering: 120, shadowing: 24, leadership: 0, teaching: 0, other: 0 },
      activities: {
        research: [{
          name: 'VUMC Neurology Research', organization: 'Vanderbilt University Medical Center',
          total_hours: 400, most_meaningful: true,
          description: 'PPMI neuroimaging datasets, MRIQC quality control',
        }],
        leadership: [
          { name: 'SaveSpots NFP', organization: 'SaveSpots', total_hours: 0, most_meaningful: true },
          { name: 'End No Sleep - Technical Director', organization: 'End No Sleep', total_hours: 0, most_meaningful: false },
        ],
        clinical: [],
        volunteering: [],
        shadowing: [],
        teaching: [],
        other: [],
      },
      entries: [],
    },
    priorities: {
      focus_topics: ['clinical experience', 'mental health technician', 'substance abuse recovery', 'pediatric volunteering', 'psych tech pre-med', 'behavioral health'],
      focus_schools: [],
      focus_queries: [
        'mental health technician pre-med clinical experience',
        'psych tech medical school application',
        'substance abuse recovery volunteer pre-med',
        'addiction recovery clinical experience medical school',
        'MAT clinic volunteer pre-med',
        'pediatric volunteering medical school application',
        'child life volunteer pre-med',
        'behavioral health technician undergraduate',
        'best clinical experiences for pre-med applicants',
        'free clinic volunteering pre-med',
        'how many clinical hours for top medical schools',
        'substance abuse clinical experience narrative medical school',
        'harm reduction to behavioral health career pipeline',
      ],
      recent_concerns: [
        'clinical hours gap — zero hours, need to start immediately',
        'interested in mental health tech, substance abuse recovery, and pediatric clinical roles',
      ],
      auto_detected_gaps: [
        'mental health tech roles for pre-meds',
        'substance abuse clinical volunteering',
        'pediatric volunteer positions',
        'Nashville behavioral health facilities',
      ],
      topic_ttls: {
        'clinical experience': '2026-03-22',
        'mental health technician': '2026-03-22',
        'substance abuse recovery': '2026-03-22',
        'pediatric volunteering': '2026-03-22',
        'psych tech pre-med': '2026-03-22',
        'behavioral health': '2026-03-22',
      },
    },
    schools: [],
    dailyBrief: {
      highlights: [
        'Clinical hours remain #1 priority — 70 hrs below minimum target',
        'Research on track at 400hr — pursue poster/publication',
        'Shadowing needs 16 more hours — schedule sessions',
      ],
    },
    curiosity: {
      queued: 12,
      resolved: 31,
      investigating: [],
      debunked: [],
    },
    liveFeed: [],
    system: {
      harvester: { status: 'running', cycle: 847, rate: 12, lastAgo: '32s ago' },
      processor: { status: 'idle', lastRun: '1h ago', geminiUsage: '87/1500' },
      thinker: { status: 'idle', lastRun: '3:47 PM', nextRun: '7am', claims: 5 },
      vault: { dedupUrls: 12847, activeSources: 4247, knowledge: 523, conflicts: 3 },
      priorities: [
        { topic: 'clinical experience', source: 'advisor session', expires: 'Mar 22' },
        { topic: 'mental health tech', source: 'advisor session', expires: 'Mar 22' },
        { topic: 'substance abuse recovery', source: 'advisor session', expires: 'Mar 22' },
      ],
    },
    vaultStats: {
      totalFiles: 4770,
      sources: {
        total: 4247, youtube: 2891, channels: 558, frontier: 423,
        reddit: 892, rPremed: 634, rMcat: 258, articles: 312, pdfs: 47,
        channelList: [
          { name: 'michael-minh-le', count: 187, pct: 45 },
          { name: 'kevin-jubbal', count: 203, pct: 38 },
          { name: 'med-school-insiders', count: 156, pct: 52 },
        ],
      },
      knowledge: {
        total: 523, schoolProfiles: 52,
        topics: [
          { name: 'admissions-strategy', count: 47 },
          { name: 'school-profiles', count: 52 },
          { name: 'mcat', count: 34 },
          { name: 'research-experience', count: 31 },
          { name: 'myths-and-corrections', count: 31 },
          { name: 'clinical-hours', count: 18 },
          { name: 'personal-statement', count: 22 },
          { name: 'extracurriculars', count: 15 },
          { name: 'letters-of-recommendation', count: 12 },
          { name: 'timeline', count: 11 },
        ],
      },
      advisor: { sessions: 14 },
      curiosity: { total: 12 },
      system: { dedupUrls: 12847, conflicts: 3 },
    },
    config: {
      section_weights: {
        narrative_hub: 1.0, readiness_matrix: 1.0, dynamic_focus: 1.0,
        hours_tracker: 1.0, school_intel: 0.5, curiosity_engine: 0.5,
      },
      topic_section_map: {
        clinical: 'hours_tracker', volunteer: 'hours_tracker',
        shadowing: 'hours_tracker', research: 'hours_tracker',
        mcat: 'mcat_command', 'mcat-prep': 'mcat_command',
        'personal-statement': 'narrative_hub', narrative: 'narrative_hub',
        'school-list': 'school_intel', 'school-profiles': 'school_intel',
        interview: 'interview_prep', mmi: 'interview_prep',
        secondaries: 'secondaries_tracker',
      },
      focus_boost_multiplier: 2.0,
    },
    recentDumps: [],
  };
}
