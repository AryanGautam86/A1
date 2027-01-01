import { useEffect, useState } from 'react'
import { listEvents, type EventCard, type EventKind } from '../../lib/api'
import { go } from '../../lib/route'
import AccountCorner from '../account/AccountCorner'
import Editor from './Editor'
import { PracticeList, PracticeProblemPage } from './Practice'
import EventPage from './EventPage'
import Take from './Take'
import { KINDS, PHASE_NAME, kindName, phase, when } from './kinds'

type Props = { hash: string; onLogOut: () => Promise<void> }

/** Platform mode: #/platform, #/platform/new, #/platform/<id>, #/platform/<id>/edit, #/platform/<id>/take,
 *  #/platform/practice, #/platform/practice/<problem> */
export default function PlatformMode({ hash, onLogOut }: Props) {
  const [, , id, step] = hash.split('/')
  let page
  if (id === 'practice' && step) page = <PracticeProblemPage slug={step} />
  else if (id === 'practice') page = <PracticeList />
  else if (id === 'new') page = <Editor />
  else if (id && step === 'edit') page = <Editor id={id} />
  else if (id && step === 'take') page = <Take id={id} />
  else if (id) page = <EventPage id={id} />
  else page = <EventList />
  return (
    <div className="platform-mode">
      {page}
      <AccountCorner onLogOut={onLogOut} />
    </div>
  )
}

type Which = 'all' | 'mine' | 'joined'

function EventList() {
  const [found, setFound] = useState<EventCard[] | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const [label, setLabel] = useState<EventKind | null>(null)
  const [which, setWhich] = useState<Which>('all')

  useEffect(() => {
    let current = true
    listEvents().then(
      (answer) => current && setFound(answer.events),
      (error: Error) => current && setProblem(error.message),
    )
    return () => {
      current = false
    }
  }, [])

  const shown = (found ?? []).filter((e) =>
    (label === null || e.kind === label) && (which === 'all' || (which === 'mine' ? e.mine : e.joined)))
  const order = { live: 0, soon: 1, ended: 2 }
  const sorted = [...shown].sort((a, b) => {
    const pa = phase(a.starts_at, a.ends_at), pb = phase(b.starts_at, b.ends_at)
    if (pa !== pb) return order[pa] - order[pb]
    // Coming up: the nearest first. Live and ended: the newest first.
    return pa === 'soon' ? Date.parse(a.starts_at) - Date.parse(b.starts_at) : Date.parse(b.starts_at) - Date.parse(a.starts_at)
  })

  return (
    <>
      <header className="apps-top">
        <button type="button" className="back" data-track="platform:back" onClick={() => go('#/home')}>← Back</button>
        <h1>Platform mode</h1>
        <div className="platform-actions">
          <button type="button" className="platform-new" data-track="platform:new" onClick={() => go('#/platform/new')}>
            + Organize an event
          </button>
          <button type="button" className="practice-button" data-track="platform:practice" onClick={() => go('#/platform/practice')}>
            <span aria-hidden="true">{'</>'}</span> Practice problems
          </button>
        </div>
      </header>
      <p className="platform-intro">
        Coding contests, online assessments, quizzes, quant tests and hackathons. Take one, or organize your own and share its link.
      </p>
      <div className="apps-groups platform-labels" role="group" aria-label="Show one label">
        <button type="button" aria-pressed={label === null} onClick={() => setLabel(null)}>All</button>
        {KINDS.map((k) => (
          <button key={k.kind} type="button" aria-pressed={label === k.kind} title={k.about}
            onClick={() => setLabel(label === k.kind ? null : k.kind)}>
            {k.name}
          </button>
        ))}
      </div>
      <div className="platform-which" role="group" aria-label="Whose events">
        {(['all', 'joined', 'mine'] as Which[]).map((w) => (
          <button key={w} type="button" aria-pressed={which === w} onClick={() => setWhich(w)}>
            {w === 'all' ? 'Everything' : w === 'joined' ? 'I took part' : 'I organize'}
          </button>
        ))}
      </div>
      {problem && <p className="apps-note">{problem}</p>}
      {!found && !problem && <p className="apps-note">Finding events…</p>}
      {found && sorted.length === 0 && (
        <p className="apps-note">
          {which === 'mine' ? 'You have not organized an event yet.' : which === 'joined' ? 'You have not taken part in an event yet.'
            : 'No events here yet.'}{' '}
          <button type="button" className="link" onClick={() => go('#/platform/new')}>Organize one</button>
        </p>
      )}
      <div className="event-grid">
        {sorted.map((e) => {
          const p = phase(e.starts_at, e.ends_at)
          return (
            <button key={e.id} type="button" className={`event-card kind-${e.kind}`} data-track="platform:open"
              onClick={() => go(`#/platform/${e.id}`)}>
              <span className="event-tags">
                <span className="event-kind">{kindName(e.kind)}</span>
                <span className={`event-phase ${p}`}>{PHASE_NAME[p]}</span>
                {e.mine && <span className="event-mine">Yours</span>}
                {!e.listed && <span className="event-mine">Link only</span>}
              </span>
              <strong>{e.title}</strong>
              <span className="event-when">
                {p === 'ended' ? `Ended ${when(e.ends_at)}` : p === 'live' ? `Until ${when(e.ends_at)}` : `Starts ${when(e.starts_at)}`}
                {e.minutes ? ` · ${e.minutes} min each` : ''}
              </span>
              <span className="event-meta">
                {e.questions} {e.questions === 1 ? 'question' : 'questions'} · {e.people} {e.people === 1 ? 'person' : 'people'}
                {e.organizer && !e.mine ? ` · by ${e.organizer}` : ''}
                {e.joined ? ' · you took part' : ''}
              </span>
            </button>
          )
        })}
      </div>
    </>
  )
}
