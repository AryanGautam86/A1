import { useCallback, useEffect, useState, type FormEvent, type ReactNode } from 'react'

// ---------- Talking to the server ----------

type Row = Record<string, string | number | boolean | null>
type Answer<T> = { status: number; body: T | null; detail: string }

async function call<T>(path: string, init?: RequestInit): Promise<Answer<T>> {
  const response = await fetch(`/api/admin${path}`, init)
  const body = response.status === 204 ? null : await response.json().catch(() => null)
  return { status: response.status, body: response.ok ? body : null, detail: typeof body?.detail === 'string' ? body.detail : '' }
}

// ---------- Small pieces ----------

const num = (value: unknown) => (typeof value === 'number' ? value.toLocaleString() : value == null ? '—' : String(value))
const capital = (text: string) => text.charAt(0).toUpperCase() + text.slice(1)
/** 'sidebar:agentic-rag' is 'Sidebar › Agentic rag', 'play_on_youtube' is 'Play on youtube'. */
const label = (name: unknown) =>
  String(name ?? '').replace(/^page:/, '').split(':')
    .map((part) => capital(part.replaceAll('-', ' ').replaceAll('_', ' '))).join(' › ')
const dayLabel = (iso: unknown) => new Date(String(iso)).toLocaleDateString([], { day: 'numeric', month: 'short' })

function when(iso: unknown) {
  if (!iso) return 'Never'
  const minutes = Math.round((Date.now() - new Date(String(iso)).getTime()) / 60000)
  if (minutes < 1) return 'Just now'
  if (minutes < 60) return `${minutes} min ago`
  if (minutes < 24 * 60) return `${Math.round(minutes / 60)} h ago`
  return dayLabel(iso)
}

function Tiles({ items }: { items: [string, unknown, string?][] }) {
  return (
    <div className="admin-tiles">
      {items.map(([name, value, note]) => (
        <div key={name} className="tile">
          <strong>{num(value)}</strong>
          <span>{name}</span>
          {note && <small>{note}</small>}
        </div>
      ))}
    </div>
  )
}

function Card({ title, children, wide }: { title: string; children: ReactNode; wide?: boolean }) {
  return <div className={`admin-card ${wide ? 'wide' : ''}`}><h2>{title}</h2>{children}</div>
}

type Series = { key: string; name: string; color: 'green' | 'red' | 'grey' }

/** Bars for each day (or hour), with the series stacked. Point at a bar for its numbers. */
function Bars({ rows, x, series, xLabel = dayLabel }: { rows: Row[]; x: string; series: Series[]; xLabel?: (v: unknown) => string }) {
  const total = (row: Row) => series.reduce((sum, s) => sum + Number(row[s.key] ?? 0), 0)
  const top = Math.max(1, ...rows.map(total))
  const every = Math.ceil(rows.length / 8) // a label on every few bars, so that they never crowd
  return (
    <>
      {series.length > 1 && (
        <div className="legend">{series.map((s) => <span key={s.key} className={s.color}>{s.name}</span>)}</div>
      )}
      <div className="bars" role="img" aria-label={series.map((s) => s.name).join(', ')}>
        {rows.map((row, i) => (
          <div
            key={String(row[x])} className="bar"
            title={`${xLabel(row[x])}: ${series.map((s) => `${num(row[s.key])} ${s.name.toLowerCase()}`).join(', ')}`}
          >
            <div className="stack" style={{ height: `${(total(row) / top) * 100}%` }}>
              {[...series].reverse().map((s) => (
                <span key={s.key} className={s.color} style={{ flexGrow: Number(row[s.key] ?? 0) }} />
              ))}
            </div>
            <small>{i % every === 0 ? xLabel(row[x]) : ''}</small>
          </div>
        ))}
      </div>
    </>
  )
}

/** A ranked list with bars, such as the most clicked buttons. */
function Ranked({ rows, name = 'name', value = 'count', extra, raw }: { rows: Row[]; name?: string; value?: string; extra?: (r: Row) => string; raw?: boolean }) {
  if (!rows.length) return <p className="hint">Nothing yet in this period.</p>
  const top = Math.max(1, ...rows.map((r) => Number(r[value] ?? 0)))
  return (
    <ul className="ranked">
      {rows.map((r, i) => (
        <li key={String(r[name]) + i}>
          <span className="what">{raw ? String(r[name]) : label(r[name])}</span>
          <span className="meter"><span style={{ width: `${(Number(r[value] ?? 0) / top) * 100}%` }} /></span>
          <span className="how-many">{num(r[value])}{extra ? <small> {extra(r)}</small> : null}</span>
        </li>
      ))}
    </ul>
  )
}

function Table({ rows, columns }: { rows: Row[]; columns: [string, string, ((r: Row) => ReactNode)?, boolean?][] }) {
  if (!rows.length) return <p className="hint">Nothing yet in this period.</p>
  return (
    <div className="table">
      <table>
        <thead><tr>{columns.map(([key, title, , n]) => <th key={key} className={n ? 'number' : ''}>{title}</th>)}</tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>{columns.map(([key, , show, n]) => <td key={key} className={n ? 'number' : ''}>{show ? show(r) : num(r[key])}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

// ---------- The sections ----------

const SECTIONS = [
  { id: 'summary', title: 'Summary' },
  { id: 'engagement', title: 'User engagement' },
  { id: 'acquisition', title: 'Acquisition' },
  { id: 'clicks', title: 'Click analysis' },
  { id: 'features', title: 'Feature usage' },
  { id: 'reliability', title: 'AI and reliability' },
  { id: 'feedback', title: 'Feedback' },
  { id: 'activity', title: 'Activity' },
] as const
type Section = (typeof SECTIONS)[number]['id']
const WITH_PERIOD: Section[] = ['engagement', 'acquisition', 'clicks', 'features', 'reliability', 'feedback']

type Data = Record<string, Row[] | Row>
const rows = (data: Data, key: string) => (data[key] as Row[] | undefined) ?? []
const one = (data: Data, key: string) => (data[key] as Row | undefined) ?? {}

function Summary({ data, open }: { data: Data; open: (s: Section) => void }) {
  const t = one(data, 'totals')
  const go = (section: Section, title: string, value: unknown, note: string) => (
    <button type="button" className="admin-jump" onClick={() => open(section)}>
      <span>{title}</span><strong>{num(value)}</strong><small>{note}</small><em>View analysis →</em>
    </button>
  )
  return (
    <>
      <Tiles items={[
        ['People', t.people], ['Active today', t.active_today], ['Messages today', t.messages_today],
        ['Success rate, 7 days', t.success_7d == null ? null : `${t.success_7d}%`],
      ]} />
      <Card title="Messages per day, last 14 days" wide>
        <Bars rows={rows(data, 'daily')} x="day" series={[{ key: 'messages', name: 'Messages', color: 'green' }]} />
      </Card>
      <div className="admin-jumps">
        {go('engagement', 'User engagement', t.active_7d, 'active people, last 7 days')}
        {go('acquisition', 'Acquisition', t.new_7d, 'new sign-ups, last 7 days')}
        {go('clicks', 'Click analysis', t.clicks_7d, 'clicks, last 7 days')}
        {go('features', 'Feature usage', t.actions_7d, 'actions done, last 7 days')}
        {go('reliability', 'AI and reliability', t.success_7d == null ? null : `${t.success_7d}%`, 'answers that finished, last 7 days')}
        {go('feedback', 'Feedback', t.liked_30d == null ? null : `${t.liked_30d}% 👍`, `${num(t.ratings_30d)} ratings, last 30 days`)}
        {go('activity', 'Activity', t.messages_7d, 'messages, last 7 days')}
      </div>
      <div className="admin-grid">
        <Card title="Most used features, 30 days"><Ranked rows={rows(data, 'top_features')} /></Card>
        <Card title="Most clicked, 30 days"><Ranked rows={rows(data, 'top_clicks')} /></Card>
      </div>
    </>
  )
}

function Engagement({ data }: { data: Data }) {
  const n = one(data, 'numbers')
  const m = one(data, 'modes')
  const stickiness = Number(n.mau) ? Math.round((100 * Number(n.dau)) / Number(n.mau)) : 0
  return (
    <>
      <Tiles items={[
        ['Daily active', n.dau, 'today'], ['Weekly active', n.wau, 'last 7 days'], ['Monthly active', n.mau, 'last 30 days'],
        ['Stickiness', `${stickiness}%`, 'daily ÷ monthly'], ['Messages per person', n.per_person, 'in this period'],
      ]} />
      <Card title="Active people and messages per day" wide>
        <Bars rows={rows(data, 'daily')} x="day" series={[
          { key: 'typed', name: 'Typed', color: 'green' }, { key: 'spoken', name: 'Spoken', color: 'red' },
        ]} />
      </Card>
      <div className="admin-grid">
        <Card title="Which mode people use">
          <Ranked rows={[
            { name: 'Voice mode', count: m.voice ?? 0 }, { name: 'Normal mode', count: m.normal ?? 0 },
            { name: 'Agentic RAG', count: m.rag ?? 0 }, { name: 'Private chats', count: m.private ?? 0 },
          ]} extra={() => 'messages'} />
        </Card>
        <Card title="How many days people came back">
          <Ranked rows={rows(data, 'loyalty')} name="bucket" value="people" extra={() => 'people'} />
        </Card>
      </div>
      <Card title="Busiest hours (India time)" wide>
        <Bars rows={rows(data, 'hours')} x="hour" xLabel={(h) => `${h}:00`} series={[{ key: 'messages', name: 'Messages', color: 'grey' }]} />
      </Card>
      <Card title="People" wide>
        <Table rows={rows(data, 'people')} columns={[
          ['name', 'Name', (r) => <>{r.name || '—'}{r.is_admin && <span className="admin-badge">admin</span>}</>],
          ['email', 'Email', (r) => String(r.email)], ['created_at', 'Joined', (r) => dayLabel(r.created_at)],
          ['last_active', 'Last active', (r) => when(r.last_active)],
          ['chats', 'Chats', undefined, true], ['rag_chats', 'RAG chats', undefined, true],
          ['typed', 'Typed', undefined, true], ['spoken', 'Spoken', undefined, true],
          ['actions', 'Actions', undefined, true], ['files', 'Files', undefined, true],
        ]} />
      </Card>
    </>
  )
}

function Acquisition({ data }: { data: Data }) {
  const n = one(data, 'numbers')
  const total = rows(data, 'daily').at(-1)?.total
  return (
    <>
      <Tiles items={[
        ['Sign-ups', n.signups, 'in this period'], ['People in total', total],
        ['Activated', `${num(n.activated)}%`, 'sent a first message'],
        ['Time to first message', n.median_minutes == null ? null : `${n.median_minutes} min`, 'median'],
      ]} />
      <Card title="Sign-ups per day" wide>
        <Bars rows={rows(data, 'daily')} x="day" series={[{ key: 'signups', name: 'Sign-ups', color: 'green' }]} />
      </Card>
      <div className="admin-grid">
        <Card title="First mode people tried"><Ranked rows={rows(data, 'first_modes')} extra={(r) => (r.count === 1 ? 'person' : 'people')} /></Card>
        <Card title="People in total, by day">
          <Bars rows={rows(data, 'daily')} x="day" series={[{ key: 'total', name: 'People', color: 'grey' }]} />
        </Card>
      </div>
      <h3 className="admin-sub">Where new people come from</h3>
      <div className="admin-grid">
        <Card title="Country"><Ranked raw rows={rows(data, 'signup_country')} extra={(r) => (r.count === 1 ? 'sign-up' : 'sign-ups')} /></Card>
        <Card title="Came from"><Ranked raw rows={rows(data, 'signup_came_from')} extra={(r) => (r.count === 1 ? 'sign-up' : 'sign-ups')} /></Card>
        <Card title="Device they signed up on"><Ranked raw rows={rows(data, 'signup_device')} extra={(r) => (r.count === 1 ? 'sign-up' : 'sign-ups')} /></Card>
        <Card title="System"><Ranked raw rows={rows(data, 'signup_os')} extra={(r) => (r.count === 1 ? 'sign-up' : 'sign-ups')} /></Card>
        <Card title="Browser"><Ranked raw rows={rows(data, 'signup_browser')} extra={(r) => (r.count === 1 ? 'sign-up' : 'sign-ups')} /></Card>
      </div>
      <h3 className="admin-sub">Devices people use (every login in this period)</h3>
      <div className="admin-grid">
        <Card title="Device"><Ranked raw rows={rows(data, 'used_device')} extra={(r) => (r.count === 1 ? 'person' : 'people')} /></Card>
        <Card title="System"><Ranked raw rows={rows(data, 'used_os')} extra={(r) => (r.count === 1 ? 'person' : 'people')} /></Card>
        <Card title="Country"><Ranked raw rows={rows(data, 'used_country')} extra={(r) => (r.count === 1 ? 'person' : 'people')} /></Card>
      </div>
      <p className="hint">
        Counted from sign-ups and logins since this was added. The country is guessed from the browser's time
        zone; no IP address or exact place is kept. "Came from" is the website that linked to A1, or the ?ref= tag
        of a shared link, such as a1-vcej.onrender.com/?ref=whatsapp.
      </p>
      <Card title="Newest people" wide>
        <Table rows={rows(data, 'newest')} columns={[
          ['name', 'Name', (r) => String(r.name || '—')], ['joined', 'Joined', (r) => when(r.joined)],
          ['country', 'Country', (r) => String(r.country ?? '—')], ['device', 'Device', (r) => String(r.device ?? '—')],
          ['first_mode', 'First used', (r) => String(r.first_mode ?? 'Not yet')],
          ['minutes_to_first', 'Minutes to first message', undefined, true],
        ]} />
      </Card>
    </>
  )
}

function Clicks({ data }: { data: Data }) {
  const daily = rows(data, 'daily')
  return (
    <>
      <Tiles items={[
        ['Clicks', daily.reduce((s, d) => s + Number(d.clicks ?? 0), 0), 'in this period'],
        ['Page views', daily.reduce((s, d) => s + Number(d.views ?? 0), 0), 'in this period'],
        ['Different buttons', rows(data, 'top').length],
      ]} />
      <Card title="Clicks and page views per day" wide>
        <Bars rows={daily} x="day" series={[
          { key: 'clicks', name: 'Clicks', color: 'green' }, { key: 'views', name: 'Page views', color: 'red' },
        ]} />
      </Card>
      <div className="admin-grid">
        <Card title="Most clicked buttons"><Ranked rows={rows(data, 'top')} extra={(r) => `· ${num(r.people)} people`} /></Card>
        <Card title="Most visited pages"><Ranked rows={rows(data, 'pages')} extra={(r) => `· ${num(r.people)} people`} /></Card>
      </div>
      <p className="hint">Only the name of the button or page is counted, never what anyone typed.</p>
    </>
  )
}

function Features({ data }: { data: Data }) {
  const tools = rows(data, 'tools')
  return (
    <>
      <Tiles items={[
        ['Actions asked', tools.reduce((s, t) => s + Number(t.asked ?? 0), 0)],
        ['Done', tools.reduce((s, t) => s + Number(t.done ?? 0), 0)],
        ['Failed', tools.reduce((s, t) => s + Number(t.failed ?? 0), 0)],
        ['Stopped by people', tools.reduce((s, t) => s + Number(t.stopped ?? 0), 0), 'rejected or expired'],
      ]} />
      <div className="admin-grid">
        <Card title="Most used features"><Ranked rows={tools} value="done" extra={(r) => `· ${num(r.people)} people`} /></Card>
        <Card title="Agents at work"><Ranked rows={rows(data, 'agents')} value="runs" extra={() => 'runs'} /></Card>
      </div>
      <Card title="Every feature" wide>
        <Table rows={tools} columns={[
          ['name', 'Feature', (r) => label(r.name)], ['asked', 'Asked', undefined, true], ['done', 'Done', undefined, true],
          ['failed', 'Failed', undefined, true], ['stopped', 'Stopped', undefined, true], ['people', 'People', undefined, true],
        ]} />
      </Card>
      <Card title="Approvals" wide>
        <Table rows={rows(data, 'approvals')} columns={[
          ['name', 'Result', (r) => label(r.name)], ['count', 'Count', undefined, true], ['by_voice', 'By voice', undefined, true],
        ]} />
      </Card>
    </>
  )
}

function Reliability({ data }: { data: Data }) {
  const daily = rows(data, 'daily')
  const sum = (k: string) => daily.reduce((s, d) => s + Number(d[k] ?? 0), 0)
  const all = sum('completed') + sum('failed') + sum('cancelled')
  return (
    <>
      <Tiles items={[
        ['Answers', all, 'in this period'], ['Finished', all ? `${Math.round((100 * sum('completed')) / all)}%` : null],
        ['Failed', sum('failed')], ['Stopped', sum('cancelled'), 'by the person'],
      ]} />
      <Card title="Answers per day" wide>
        <Bars rows={daily} x="day" series={[
          { key: 'completed', name: 'Finished', color: 'green' }, { key: 'failed', name: 'Failed', color: 'red' },
          { key: 'cancelled', name: 'Stopped', color: 'grey' },
        ]} />
      </Card>
      <Card title="AI models" wide>
        <Table rows={rows(data, 'models')} columns={[
          ['name', 'Model', (r) => String(r.name)], ['runs', 'Runs', undefined, true], ['calls', 'AI calls', undefined, true],
          ['input_tokens', 'Tokens in', undefined, true], ['output_tokens', 'Tokens out', undefined, true],
          ['seconds', 'Seconds per run', undefined, true],
        ]} />
      </Card>
      <Card title="Most common problems" wide>
        <Ranked rows={rows(data, 'errors')} name="error" />
      </Card>
    </>
  )
}

const REASON: Record<string, string> = {
  wrong: 'Wrong answer', slow: 'Too slow', no_action: "Didn't do the action", misheard: 'Misheard me', other: 'Other',
}
const MODE: Record<string, string> = { voice: 'Voice mode', normal: 'Normal mode', rag: 'Agentic RAG' }

const KIND: Record<string, string> = { bug: 'Bug', idea: 'Idea', other: 'Other' }

function FeedbackSection({ data }: { data: Data }) {
  const n = one(data, 'numbers')
  const sent = one(data, 'sent')
  const liked = Number(n.ratings) ? `${Math.round((100 * Number(n.up)) / Number(n.ratings))}%` : null
  const recent = rows(data, 'recent')
  return (
    <>
      <Tiles items={[
        ['Ratings', n.ratings, 'in this period'], ['👍 Good', n.up], ['👎 Bad', n.down],
        ['Liked', liked, '👍 of all ratings'], ['Comments', n.comments],
      ]} />
      <Card title="👍 and 👎 per day" wide>
        <Bars rows={rows(data, 'daily')} x="day" series={[
          { key: 'up', name: '👍 Good', color: 'green' }, { key: 'down', name: '👎 Bad', color: 'red' },
        ]} />
      </Card>
      <div className="admin-grid">
        <Card title="Liked, by mode">
          <Ranked rows={rows(data, 'modes').map((m) => ({ ...m, name: MODE[String(m.name)] ?? m.name }))} value="good"
            extra={(r) => `% · ${num(r.up)} 👍 ${num(r.down)} 👎`} />
        </Card>
        <Card title="Why answers were bad">
          <Ranked rows={rows(data, 'reasons').map((r) => ({ ...r, name: REASON[String(r.name)] ?? r.name }))} extra={() => '👎'} />
        </Card>
      </div>
      <Card title="Features with the most 👎" wide>
        <Table rows={rows(data, 'features')} columns={[
          ['name', 'Feature', (r) => label(r.name)], ['down', '👎', undefined, true], ['up', '👍', undefined, true],
        ]} />
      </Card>
      <h3 className="admin-sub">Sent from the account menu</h3>
      <Tiles items={[
        ['Messages', sent.sent, 'in this period'], ['Bugs', sent.bugs], ['Ideas', sent.ideas],
        ['Average rating', sent.stars == null ? null : `${sent.stars} ★`, `from ${num(sent.rated)} ratings`],
      ]} />
      <div className="admin-grid">
        <Card title="Star ratings of A1">
          <Ranked rows={rows(data, 'stars').map((r) => ({ ...r, name: '★'.repeat(Number(r.stars)) }))} extra={() => 'people'} />
        </Card>
        <Card title="Bugs and ideas">
          {rows(data, 'messages').length === 0 && <p className="hint">Nothing yet in this period.</p>}
          <ul className="admin-comments">
            {rows(data, 'messages').map((f, i) => (
              <li key={i}>
                <div className="meta">
                  <span className={`tag ${f.kind}`}>{KIND[String(f.kind)] ?? String(f.kind)}</span>
                  <strong>{String(f.who || 'Someone')}</strong>
                  {f.stars != null && <span>{'★'.repeat(Number(f.stars))}</span>}
                  {f.page && <span className="hint">on {label(f.page)}</span>}
                  <span className="time">{when(f.created_at)}</span>
                </div>
                <p>{String(f.message)}</p>
              </li>
            ))}
          </ul>
        </Card>
      </div>
      <Card title="Bad answers and comments" wide>
        {recent.length === 0 && <p className="hint">Nothing yet in this period.</p>}
        <ul className="admin-comments">
          {recent.map((f, i) => (
            <li key={i}>
              <div className="meta">
                <span>{Number(f.rating) === 1 ? '👍' : '👎'}</span>
                <strong>{String(f.who || 'Someone')}</strong>
                <span>{MODE[String(f.mode)] ?? String(f.mode)}</span>
                {f.reason && <span className="tag">{REASON[String(f.reason)] ?? String(f.reason)}</span>}
                <span className="time">{when(f.created_at)}</span>
              </div>
              {f.comment && <p>“{String(f.comment)}”</p>}
              {Array.isArray(f.features) && f.features.length > 0 && (
                <p className="hint">Features: {(f.features as string[]).map(label).join(', ')}</p>
              )}
              {f.question && (
                <details>
                  <summary>Shared question and answer</summary>
                  <p><b>Asked:</b> {String(f.question)}</p>
                  <p><b>A1:</b> {String(f.answer)}</p>
                </details>
              )}
            </li>
          ))}
        </ul>
      </Card>
    </>
  )
}

function Activity({ data }: { data: Data }) {
  const recent = rows(data, 'recent')
  return (
    <Card title="Recent actions" wide>
      {recent.length === 0 && <p className="hint">Nothing yet.</p>}
      <ul className="admin-feed">
        {recent.map((e, i) => (
          <li key={i}>
            <span className="time">{when(e.created_at)}</span>
            <strong>{String(e.who || 'Someone')}</strong>
            <span>{e.actor === 'user' ? '' : `${e.actor}: `}{String(e.action)}{e.target ? ` ${label(e.target)}` : ''}</span>
          </li>
        ))}
      </ul>
    </Card>
  )
}

// ---------- The page ----------

/** Only for admins, after the admin password. Counts and times, never the text of chats. */
export default function AdminPage() {
  const [state, setState] = useState<'loading' | 'locked' | 'open' | 'refused'>('loading')
  const [section, setSection] = useState<Section>('summary')
  const [days, setDays] = useState(30)
  const [data, setData] = useState<Data | null>(null)
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async (which: Section, period: number) => {
    setData(null)
    const answer = await call<Data>(WITH_PERIOD.includes(which) ? `/${which}?days=${period}` : `/${which}`)
    if (answer.status === 423) setState('locked')
    else if (answer.body) {
      setData(answer.body)
      setState('open')
    } else {
      setError(answer.detail || 'The backend is not responding.')
      setState('refused')
    }
  }, [])

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- loads the chosen section
    void load(section, days)
  }, [load, section, days])

  async function unlock(event: FormEvent) {
    event.preventDefault()
    setError(null)
    const answer = await call('/unlock', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ password }),
    })
    setPassword('')
    if (answer.status === 204) {
      setSection('summary')
      void load('summary', days)
    } else setError(answer.detail || 'That did not work.')
  }

  async function lock() {
    await call('/lock', { method: 'POST' })
    setData(null)
    setState('locked')
  }

  if (state === 'refused') return <section className="admin"><p className="error" role="alert">{error}</p></section>
  if (state === 'locked') {
    return (
      <section className="admin">
        <form className="admin-lock" onSubmit={unlock}>
          <h2>Admin password</h2>
          <p>The dashboard has its own password.</p>
          <input
            type="password" aria-label="Admin password" autoFocus required autoComplete="off"
            value={password} onChange={(event) => setPassword(event.target.value)}
          />
          <button type="submit" className="primary">Open dashboard</button>
          {error && <p className="error" role="alert">{error}</p>}
        </form>
      </section>
    )
  }

  const title = SECTIONS.find((s) => s.id === section)?.title
  return (
    <section className="admin">
      <nav className="admin-nav" aria-label="Dashboard sections">
        {SECTIONS.map((s) => (
          <button key={s.id} type="button" aria-current={section === s.id ? 'page' : undefined} onClick={() => setSection(s.id)}>
            {s.title}
          </button>
        ))}
      </nav>
      <div className="admin-head">
        <h2>{title}</h2>
        <span>
          {WITH_PERIOD.includes(section) && (
            <select aria-label="Period" value={days} onChange={(event) => setDays(Number(event.target.value))}>
              <option value={7}>Last 7 days</option>
              <option value={30}>Last 30 days</option>
              <option value={90}>Last 90 days</option>
            </select>
          )}
          <button type="button" onClick={() => void load(section, days)}>Refresh</button>
          <button type="button" onClick={() => void lock()}>Lock</button>
        </span>
      </div>
      {!data ? <p>Loading…</p> : (
        <div className="admin-body">
          {section === 'summary' && <Summary data={data} open={setSection} />}
          {section === 'engagement' && <Engagement data={data} />}
          {section === 'acquisition' && <Acquisition data={data} />}
          {section === 'clicks' && <Clicks data={data} />}
          {section === 'features' && <Features data={data} />}
          {section === 'reliability' && <Reliability data={data} />}
          {section === 'feedback' && <FeedbackSection data={data} />}
          {section === 'activity' && <Activity data={data} />}
          <p className="hint">Counts and times only: nobody&apos;s chat text, files or memories are shown here.</p>
        </div>
      )}
    </section>
  )
}
