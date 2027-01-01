import { useCallback, useEffect, useState, type KeyboardEvent } from 'react'
import { finishEvent, getPaper, sendAnswer, type Marked, type Paper, type PaperQuestion, type SavedAnswer } from '../../lib/api'
import { go } from '../../lib/route'
import { left, points } from './kinds'
import { Proctor } from './Proctor'
import { anyCheck, confirmOwn } from './kinds'
import { LANGUAGE_HINT, LANGUAGE_NAME, runProgram, sameOutput, type Language, type RunResult } from './runner'

/** Taking an event: the questions, the time left, and the answers, marked by the server. */
export default function Take({ id }: { id: string }) {
  const [paper, setPaper] = useState<Paper | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const [offset, setOffset] = useState(0)
  const [at, setAt] = useState(0)
  const [clock, setClock] = useState(() => Date.now())

  useEffect(() => {
    let current = true
    getPaper(id).then(
      (found) => {
        if (!current) return
        setOffset(Date.parse(found.now) - Date.now())
        setPaper(found)
      },
      (error: Error) => current && setProblem(error.message),
    )
    const ticking = setInterval(() => setClock(Date.now()), 1000)
    return () => {
      current = false
      clearInterval(ticking)
    }
  }, [id])

  const saved = useCallback((question: string, answer: SavedAnswer, marked: Marked) => {
    setPaper((old) => old && {
      ...old,
      questions: old.questions.map((q) => q.id !== question ? q : {
        ...q, answer: marked.note ? q.answer : answer, tries: (q.tries ?? 0) + 1,
        ...(marked.verdict !== undefined && !marked.note && { verdict: marked.verdict, score: marked.score }),
      }),
    })
  }, [])

  if (!paper) {
    return (
      <>
        <header className="apps-top">
          <button type="button" className="back" onClick={() => go(`#/platform/${id}`)}>← Back</button>
        </header>
        <p className="apps-note">{problem ?? 'Opening the questions…'}</p>
      </>
    )
  }

  const remaining = Date.parse(paper.deadline) - (clock + offset)
  const closed = paper.finished || remaining <= 0
  const question = paper.questions[at]
  const total = paper.questions.reduce((sum, q) => sum + (q.score ?? 0), 0)

  async function finish() {
    const open = paper!.questions.filter((q) => !q.answer).length
    const warn = open ? `${open} ${open === 1 ? 'question is' : 'questions are'} not answered. ` : ''
    if (!confirmOwn(`${warn}Finish now? You cannot change your answers after this.`)) return
    try {
      await finishEvent(id)
      go(`#/platform/${id}`)
    } catch (error) {
      setProblem((error as Error).message)
    }
  }

  return (
    <div className="take">
      {anyCheck(paper.proctoring) && <Proctor id={id} proctoring={paper.proctoring!} active={!closed} />}
      <header className="take-top">
        <button type="button" className="back" onClick={() => go(`#/platform/${id}`)}>← Event</button>
        <span className={`take-timer${!closed && remaining < 5 * 60_000 ? ' hurry' : ''}`} role="timer" aria-live="off">
          {paper.finished ? 'Finished' : closed ? 'Time is up' : `${left(remaining)} left`}
        </span>
        {paper.show_marks && <span className="take-total">{points(total)} so far</span>}
        {!closed && <button type="button" className="platform-new" onClick={() => void finish()}>Finish</button>}
      </header>
      {problem && <p className="form-problem" role="alert">{problem}</p>}
      {closed && (
        <p className="apps-said">
          {paper.finished ? 'You have finished.' : 'Time is up.'} These are your answers
          {paper.show_marks ? ' and their marks.' : '. Marks are shown when the event ends.'}
        </p>
      )}
      <div className="take-body">
        <nav className="take-nav" aria-label="Questions">
          {paper.questions.map((q, i) => (
            <button key={q.id} type="button" aria-current={i === at ? 'step' : undefined}
              className={q.verdict === 'Correct' || q.verdict === 'Accepted' ? 'right' : q.answer ? 'done' : ''}
              title={q.title} onClick={() => setAt(i)}>
              {i + 1}
            </button>
          ))}
        </nav>
        <article className="take-question" key={question.id}>
          <h2>{at + 1}. {question.title}</h2>
          <p className="take-points">
            {points(question.points)}{question.minus ? ` · ${question.minus} taken away if wrong` : ''}
            {question.tries ? ` · ${question.tries} ${question.tries === 1 ? 'try' : 'tries'}` : ''}
          </p>
          {question.body && <p className="event-about">{question.body}</p>}
          {question.kind === 'choice' && <ChoiceQ id={id} q={question} closed={closed} onSaved={saved} />}
          {question.kind === 'answer' && <AnswerQ id={id} q={question} closed={closed} onSaved={saved} />}
          {question.kind === 'code' && <CodeQ id={id} q={question} closed={closed} onSaved={saved} />}
          {question.kind === 'task' && <TaskQ id={id} q={question} closed={closed} onSaved={saved} />}
          <Verdict q={question} />
          <div className="take-steps">
            <button type="button" disabled={at === 0} onClick={() => setAt(at - 1)}>← Previous</button>
            <button type="button" disabled={at === paper.questions.length - 1} onClick={() => setAt(at + 1)}>Next →</button>
          </div>
        </article>
      </div>
    </div>
  )
}

type QProps = {
  id: string; q: PaperQuestion; closed: boolean; onSaved: (question: string, answer: SavedAnswer, marked: Marked) => void
  /** Where the answer goes, if not to the event (practice problems). */
  sendVia?: (answer: SavedAnswer & { outputs?: string[] }) => Promise<Marked>
}

export function Verdict({ q }: { q: PaperQuestion }) {
  if (!q.answer) return null
  if (q.verdict === undefined) return <p className="verdict saved">Saved.</p>
  const good = q.verdict === 'Correct' || q.verdict === 'Accepted'
  return (
    <p className={`verdict ${good ? 'good' : q.score ? 'part' : q.verdict === 'Waiting for marks' ? 'saved' : 'bad'}`}>
      {q.verdict}{q.score !== null && q.score !== undefined ? ` · ${points(q.score)}` : ''}
    </p>
  )
}

function useSend({ id, q, onSaved, sendVia }: QProps) {
  const [busy, setBusy] = useState(false)
  const [said, setSaid] = useState('')
  const send = async (answer: SavedAnswer & { outputs?: string[] }) => {
    setBusy(true)
    setSaid('')
    try {
      const marked = sendVia ? await sendVia(answer) : await sendAnswer(id, q.id, answer)
      const { outputs: _, ...kept } = answer
      onSaved(q.id, kept, marked)
      if (marked.note) setSaid(`${marked.verdict}. ${marked.note}`)
    } catch (error) {
      setSaid((error as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return { busy, said, setSaid, send }
}

function ChoiceQ(props: QProps) {
  const { q, closed } = props
  const { busy, said, send } = useSend(props)
  const picked = q.answer?.picked ?? []
  const choose = (i: number) => {
    const next = q.multiple ? (picked.includes(i) ? picked.filter((p) => p !== i) : [...picked, i].sort()) : [i]
    void send({ picked: next })
  }
  return (
    <fieldset className="take-options" disabled={closed || busy}>
      <legend className="visually-hidden">Options</legend>
      {q.multiple && <p className="editor-hint">More than one option can be right.</p>}
      {q.options!.map((option, i) => (
        <label key={i} className={picked.includes(i) ? 'picked' : ''}>
          <input type={q.multiple ? 'checkbox' : 'radio'} name={q.id} checked={picked.includes(i)} onChange={() => choose(i)} />
          {option}
        </label>
      ))}
      {said && <p className="form-problem">{said}</p>}
    </fieldset>
  )
}

function AnswerQ(props: QProps) {
  const { q, closed } = props
  const { busy, said, send } = useSend(props)
  const [text, setText] = useState(q.answer?.text ?? '')
  return (
    <form className="take-answer" onSubmit={(e) => {
      e.preventDefault()
      void send({ text })
    }}>
      <input value={text} maxLength={500} disabled={closed} inputMode={q.number ? 'decimal' : undefined}
        placeholder={q.number ? 'Your answer, a number' : 'Your answer'} aria-label="Your answer" onChange={(e) => setText(e.target.value)} />
      {!closed && <button type="submit" disabled={busy || text === (q.answer?.text ?? '')}>{busy ? 'Saving…' : 'Save'}</button>}
      {said && <p className="form-problem">{said}</p>}
    </form>
  )
}

function TaskQ(props: QProps) {
  const { q, closed } = props
  const { busy, said, send } = useSend(props)
  const [text, setText] = useState(q.answer?.text ?? '')
  return (
    <form className="take-answer task" onSubmit={(e) => {
      e.preventDefault()
      void send({ text })
    }}>
      <textarea rows={5} value={text} maxLength={5000} disabled={closed} placeholder="What you made, and its link"
        aria-label="Your work" onChange={(e) => setText(e.target.value)} />
      {!closed && <button type="submit" disabled={busy || !text.trim()}>{busy ? 'Sending…' : 'Send'}</button>}
      {said && <p className="form-problem">{said}</p>}
    </form>
  )
}

const draftKey = (question: string, language: Language) => `a1-code-${question}-${language}`

export function CodeQ(props: QProps) {
  const { q, closed } = props
  const { busy, said, setSaid, send } = useSend(props)
  const languages = q.languages ?? ['python']
  const [language, setLanguage] = useState<Language>(q.answer?.language ?? languages[0])
  const startCode = (l: Language) =>
    localStorage.getItem(draftKey(q.id, l)) ?? (q.answer?.language === l ? q.answer.code : undefined) ?? q.starter?.[l] ?? ''
  const [code, setCode] = useState(() => startCode(language))
  const [status, setStatus] = useState('')
  const [tried, setTried] = useState<RunResult[] | null>(null)
  const samples = q.samples ?? []

  const edit = (next: string) => {
    setCode(next)
    try {
      localStorage.setItem(draftKey(q.id, language), next)
    } catch {
      // Full storage: the draft is only kept on the page.
    }
  }

  const tab = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key !== 'Tab' || e.shiftKey) return
    e.preventDefault()
    const area = e.currentTarget
    const { selectionStart: s, selectionEnd: end } = area
    edit(code.slice(0, s) + '    ' + code.slice(end))
    requestAnimationFrame(() => area.setSelectionRange(s + 4, s + 4))
  }

  async function tryExamples() {
    setSaid('')
    try {
      setTried(await runProgram({ language, code, inputs: samples.map((s) => s.input), seconds: q.seconds ?? 2, onStatus: setStatus }))
    } catch (error) {
      setSaid((error as Error).message)
    }
  }

  async function submit() {
    setSaid('')
    try {
      const results = await runProgram({ language, code, inputs: q.inputs ?? [], seconds: q.seconds ?? 2, onStatus: setStatus })
      const stopped = results.find((r) => r.verdict === 'time')
      if (stopped) setStatus(`A test took longer than ${q.seconds ?? 2} seconds, so it counts as wrong.`)
      await send({ language, code, outputs: results.map((r) => r.output) })
    } catch (error) {
      setSaid((error as Error).message)
    }
  }

  const running = status.endsWith('…')
  return (
    <div className="take-code">
      {samples.length > 0 && (
        <div className="samples">
          {samples.map((s, i) => (
            <div key={i} className="sample">
              <div><h4>Example {i + 1} input</h4><pre>{s.input || ' '}</pre></div>
              <div><h4>Output</h4><pre>{s.output || ' '}</pre></div>
            </div>
          ))}
        </div>
      )}
      <div className="code-bar">
        <select value={language} disabled={closed} aria-label="Language" onChange={(e) => {
          const l = e.target.value as Language
          setLanguage(l)
          setCode(startCode(l))
          setTried(null)
        }}>
          {languages.map((l) => <option key={l} value={l}>{LANGUAGE_NAME[l]}</option>)}
        </select>
        <small className="editor-hint">
          {LANGUAGE_HINT[language]}
        </small>
      </div>
      <textarea className="code-area take-editor" rows={14} spellCheck={false} value={code} readOnly={closed}
        aria-label="Your code" onKeyDown={tab} onChange={(e) => edit(e.target.value)} />
      {!closed && (
        <div className="code-actions">
          <button type="button" disabled={running || busy || !code.trim() || samples.length === 0} onClick={() => void tryExamples()}>
            Run the examples
          </button>
          <button type="button" className="platform-new" disabled={running || busy || !code.trim()} onClick={() => void submit()}>
            {busy ? 'Sending…' : 'Submit'}
          </button>
          {status && <span className="editor-hint" role="status">{status}</span>}
        </div>
      )}
      {said && <p className="form-problem">{said}</p>}
      {tried && (
        <div className="tried">
          {tried.map((r, i) => {
            const good = r.verdict === 'done' && sameOutput(r.output, samples[i].output)
            return (
              <details key={i} className={good ? 'good' : 'bad'} open={!good}>
                <summary>Example {i + 1}: {good ? 'right' : r.verdict === 'time' ? 'too slow' : r.verdict === 'error' ? 'error' : 'wrong output'} · {r.ms} ms</summary>
                {!good && (
                  <div className="sample">
                    <div><h4>Your output</h4><pre>{r.output || ' '}</pre></div>
                    <div><h4>Expected</h4><pre>{samples[i].output || ' '}</pre></div>
                  </div>
                )}
                {r.error && <pre className="run-error">{r.error}</pre>}
              </details>
            )
          })}
        </div>
      )}
    </div>
  )
}
