import { Fragment, useCallback, useEffect, useState } from 'react'
import { deleteEvent, getEvent, getResults, giveMarks, startEvent, type EventView, type Results } from '../../lib/api'
import { go } from '../../lib/route'
import { PHASE_NAME, kindName, left, phase, points, when } from './kinds'
import { ProctorCheck, ProctorLogView } from './Proctor'
import { anyCheck, checksText } from './kinds'

/** One event: what it is, taking part, and the results. The organizer also changes and marks it. */
export default function EventPage({ id }: { id: string }) {
  const [event, setEvent] = useState<EventView | null>(null)
  const [results, setResults] = useState<Results | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const [said, setSaid] = useState<string | null>(null)
  const [offset, setOffset] = useState(0) // the server's clock minus this one
  const [clock, setClock] = useState(() => Date.now())
  const [checking, setChecking] = useState(false)

  const load = useCallback(async () => {
    try {
      const found = await getEvent(id)
      setOffset(Date.parse(found.now) - Date.now())
      setEvent(found)
      setResults(await getResults(id))
    } catch (error) {
      setProblem((error as Error).message)
    }
  }, [id])

  useEffect(() => {
    const first = setTimeout(() => void load(), 0)
    const ticking = setInterval(() => setClock(Date.now()), 1000)
    // The leaderboard and the number of people change while the event runs.
    const fresh = setInterval(() => document.visibilityState === 'visible' && void load(), 20_000)
    return () => {
      clearTimeout(first)
      clearInterval(ticking)
      clearInterval(fresh)
    }
  }, [load])

  if (!event) {
    return (
      <>
        <header className="apps-top">
          <button type="button" className="back" onClick={() => go('#/platform')}>← Back</button>
        </header>
        <p className="apps-note">{problem ?? 'Opening…'}</p>
      </>
    )
  }

  const now = clock + offset
  const p = phase(event.starts_at, event.ends_at, now)
  const me = event.me
  const myTimeLeft = me && !me.finished_at ? Date.parse(me.deadline) - now : 0

  async function start(agreed = false) {
    if (anyCheck(event!.proctoring) && !agreed) {
      setChecking(true)
      return
    }
    setChecking(false)
    const timed = event!.minutes ? `You will have ${event!.minutes} minutes from now, and the timer does not stop. ` : ''
    if (!agreed && !confirm(`${timed}Start “${event!.title}”?`)) return
    try {
      await startEvent(id)
      go(`#/platform/${id}/take`)
    } catch (error) {
      setSaid((error as Error).message)
    }
  }

  async function remove() {
    if (!confirm(`Delete “${event!.title}” with all its answers and results? This cannot be undone.`)) return
    try {
      await deleteEvent(id)
      go('#/platform')
    } catch (error) {
      setSaid((error as Error).message)
    }
  }

  async function share() {
    const link = `${location.origin}${location.pathname}#/platform/${id}`
    try {
      await navigator.clipboard.writeText(link)
      setSaid('The link was copied. People who open it and log in can take part.')
    } catch {
      setSaid(`The link: ${link}`)
    }
  }

  return (
    <>
      <header className="apps-top">
        <button type="button" className="back" onClick={() => go('#/platform')}>← Back</button>
        <h1>{event.title}</h1>
      </header>
      <div className="event-head">
        <span className="event-tags">
          <span className="event-kind">{kindName(event.kind)}</span>
          <span className={`event-phase ${p}`}>{PHASE_NAME[p]}</span>
          {!event.listed && <span className="event-mine">Link only</span>}
        </span>
        <dl className="event-facts">
          <div><dt>Starts</dt><dd>{when(event.starts_at)}</dd></div>
          <div><dt>Ends</dt><dd>{when(event.ends_at)}</dd></div>
          <div><dt>Time</dt><dd>{event.minutes ? `${event.minutes} minutes each` : 'Until the end'}</dd></div>
          <div><dt>Questions</dt><dd>{event.questions} · {points(event.points)}</dd></div>
          {event.organizer && <div><dt>Organizer</dt><dd>{event.mine ? 'You' : event.organizer}</dd></div>}
          <div><dt>Marks shown</dt><dd>{event.results === 'now' ? 'At once' : 'When it ends'}</dd></div>
          {anyCheck(event.proctoring) && <div><dt>Proctored</dt><dd className="proctor-on">{checksText(event.proctoring)}</dd></div>}
        </dl>
        {event.about && <p className="event-about">{event.about}</p>}
      </div>

      {said && <p className="apps-said" role="status">{said}</p>}

      <div className="event-actions">
        {event.mine ? (
          <>
            <button type="button" className="platform-new" onClick={() => void share()}>Copy the link</button>
            <button type="button" onClick={() => go(`#/platform/${id}/edit`)}>Change</button>
            <button type="button" className="danger" onClick={() => void remove()}>Delete</button>
            <span className="apps-note">{event.started ?? 0} {event.started === 1 ? 'person has' : 'people have'} started.</span>
          </>
        ) : p === 'soon' ? (
          <p className="event-status">Starts in {left(Date.parse(event.starts_at) - now)}.</p>
        ) : me && !me.finished_at && myTimeLeft > 0 ? (
          <>
            <button type="button" className="platform-new" onClick={() => go(`#/platform/${id}/take`)}>Continue</button>
            <span className="event-status">{left(myTimeLeft)} left.</span>
          </>
        ) : me ? (
          <>
            <p className="event-status">{me.finished_at ? 'You have finished.' : 'Your time is up.'}</p>
            <button type="button" onClick={() => go(`#/platform/${id}/take`)}>See your answers</button>
          </>
        ) : p === 'live' ? (
          <button type="button" className="platform-new" onClick={() => void start()}>Start</button>
        ) : (
          <p className="event-status">This event has ended.</p>
        )}
      </div>

      <ResultsView id={id} event={event} results={results} onMarked={load} />
      {checking && (
        <ProctorCheck proctoring={event.proctoring} minutes={event.minutes}
          onAgree={() => void start(true)} onCancel={() => setChecking(false)} />
      )}
    </>
  )
}

function duration(seconds: number | null) {
  if (seconds === null) return '–'
  const h = Math.floor(seconds / 3600), m = Math.floor((seconds % 3600) / 60), s = seconds % 60
  return h ? `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}` : `${m}:${String(s).padStart(2, '0')}`
}

function ResultsView({ id, event, results, onMarked }: { id: string; event: EventView; results: Results | null; onMarked: () => Promise<void> }) {
  const [open, setOpen] = useState<string | null>(null)
  if (!results) return null
  if (!results.shown) {
    return <section className="results"><h2>Leaderboard</h2><p className="apps-note">{results.reason}</p></section>
  }
  return (
    <section className="results" aria-labelledby="board-title">
      <h2 id="board-title">Leaderboard</h2>
      {results.board.length === 0 ? (
        <p className="apps-note">Nobody has taken part yet.</p>
      ) : (
        <table className="board">
          <thead>
            <tr>
              <th>#</th><th>Name</th><th>Marks</th><th>Answered</th><th title="From starting to the last answer that gained marks">Time</th>
              {results.proctored && <th title="Things noted by proctoring">Flags</th>}{event.mine && <th />}
            </tr>
          </thead>
          <tbody>
            {results.board.map((line) => (
              <Fragment key={line.rank}>
                <tr className={line.me ? 'me' : ''}>
                  <td>{line.rank}</td>
                  <td>{line.name}{line.me ? ' (you)' : ''}</td>
                  <td>{Number.isInteger(line.score) ? line.score : line.score.toFixed(2)}</td>
                  <td>{line.answered}</td>
                  <td>{duration(line.seconds)}</td>
                  {results.proctored && <td className={line.flags ? 'flagged' : ''}>{line.flags ?? 0}{line.photos ? ` · ${line.photos} 📷` : ''}</td>}
                  {event.mine && (
                    <td>
                      <button type="button" className="link" aria-expanded={open === line.id} onClick={() => setOpen(open === line.id ? null : line.id!)}>
                        {open === line.id ? 'Hide answers' : 'Answers'}
                      </button>
                    </td>
                  )}
                </tr>
                {event.mine && open === line.id && (
                  <tr className="board-answers">
                    <td colSpan={7}>
                      {results.proctored && <ProctorLogView id={id} person={line.id!} />}
                      <PersonAnswers id={id} person={line.id!} event={event} results={results} onMarked={onMarked} />
                    </td>
                  </tr>
                )}
              </Fragment>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}

type PersonProps = {
  id: string; person: string; event: EventView
  results: Extract<Results, { shown: true }>; onMarked: () => Promise<void>
}

/** For the organizer: one person's answers in question order, and marks for hackathon work. */
function PersonAnswers({ id, person, event, results, onMarked }: PersonProps) {
  const order = event.question_ids ?? []
  const mine = (results.answers ?? [])
    .filter((a) => a.person === person)
    .sort((a, b) => order.indexOf(a.question) - order.indexOf(b.question))
  return (
    <div className="person-answers">
      {mine.length === 0 && <p className="apps-note">No answers yet.</p>}
      {mine.map((a) => {
        const at = order.indexOf(a.question)
        const title = at >= 0 ? `${at + 1}. ${event.spec?.[at]?.title ?? ''}` : 'Question'
        const spec = at >= 0 ? event.spec?.[at] : undefined
        const options = spec?.kind === 'choice' ? spec.options : undefined
        return <AnswerLine key={a.question} id={id} person={person} title={title} options={options} answer={a} onMarked={onMarked} />
      })}
    </div>
  )
}

function AnswerLine({ id, person, title, options, answer, onMarked }: {
  id: string; person: string; title: string; options?: string[]; onMarked: () => Promise<void>
  answer: NonNullable<Extract<Results, { shown: true }>['answers']>[number]
}) {
  const [marks, setMarks] = useState(answer.score === null ? '' : String(answer.score))
  const [said, setSaid] = useState('')
  const a = answer.answer
  const waiting = answer.verdict === 'Waiting for marks' || answer.verdict === 'Marked'
  return (
    <div className="answer-line">
      <h4>{title}</h4>
      <p>
        <strong>{answer.verdict}</strong> · {answer.score === null ? 'not marked' : points(answer.score)} · {answer.tries}{' '}
        {answer.tries === 1 ? 'try' : 'tries'}
      </p>
      {a.code !== undefined && <pre className="code-area">{a.code}</pre>}
      {a.text !== undefined && <p className="event-about">{a.text}</p>}
      {a.picked !== undefined && (
        <p>Picked: {a.picked.map((i) => (options?.[i] !== undefined ? `“${options[i]}”` : `option ${i + 1}`)).join(', ') || 'nothing'}</p>
      )}
      {waiting && (
        <form className="marks-form" onSubmit={async (e) => {
          e.preventDefault()
          try {
            await giveMarks(id, answer.question, person, Number(marks))
            setSaid('Saved.')
            await onMarked()
          } catch (error) {
            setSaid((error as Error).message)
          }
        }}>
          <label>Marks <input type="number" min={0} step={0.5} value={marks} onChange={(e) => setMarks(e.target.value)} required /></label>
          <button type="submit">Save marks</button>
          {said && <span role="status">{said}</span>}
        </form>
      )}
    </div>
  )
}
