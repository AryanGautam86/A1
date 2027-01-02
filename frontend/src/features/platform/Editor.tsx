import { useEffect, useId, useState } from 'react'
import { changeEvent, createEvent, getEvent, type EventDetails, type QuestionSpec, type Sample } from '../../lib/api'
import { go } from '../../lib/route'
import { codeKey } from './codeKeys'
import Generate from './Generate'
import { KINDS, QUESTION_KINDS, newQuestion } from './kinds'
import { LANGUAGES, LANGUAGE_NAME, runProgram, type Language } from './runner'

const toInput = (iso: string) => {
  const d = new Date(iso)
  return new Date(d.getTime() - d.getTimezoneOffset() * 60_000).toISOString().slice(0, 16)
}

function fresh(): EventDetails {
  const start = new Date(Math.ceil(Date.now() / 900_000) * 900_000 + 900_000) // 15 to 30 minutes from now
  return {
    kind: 'coding', title: '', about: '', starts_at: start.toISOString(),
    ends_at: new Date(start.getTime() + 2 * 3600_000).toISOString(), minutes: null, listed: true, results: 'now',
    proctoring: { camera: false, microphone: false, screen: false },
  }
}

/** Organizing an event: new (no id) or changing one. */
export default function Editor({ id }: { id?: string }) {
  const [details, setDetails] = useState<EventDetails | null>(id ? null : fresh())
  const [questions, setQuestions] = useState<QuestionSpec[]>(id ? [] : [newQuestion('code')])
  const [started, setStarted] = useState(0)
  const [problem, setProblem] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (!id) return
    let current = true
    getEvent(id).then(
      (found) => {
        if (!current) return
        if (!found.mine || !found.spec) {
          setProblem('Only the organizer can change this event.')
          return
        }
        const { kind, title, about, starts_at, ends_at, minutes, listed, results } = found
        const proctoring = found.proctoring ?? { camera: false, microphone: false, screen: false }
        setDetails({ kind, title, about, starts_at, ends_at, minutes, listed, results, proctoring })
        setQuestions(found.spec)
        setStarted(found.started ?? 0)
      },
      (error: Error) => current && setProblem(error.message),
    )
    return () => {
      current = false
    }
  }, [id])

  if (!details) {
    return (
      <>
        <header className="apps-top">
          <button type="button" className="back" onClick={() => go('#/platform')}>← Back</button>
          <h1>Change the event</h1>
        </header>
        <p className="apps-note">{problem ?? 'Opening…'}</p>
      </>
    )
  }

  const set = (changes: Partial<EventDetails>) => setDetails({ ...details, ...changes })
  const locked = started > 0
  const kindInfo = KINDS.find((k) => k.kind === details.kind)!

  function changeKind(kind: EventDetails['kind']) {
    const first = KINDS.find((k) => k.kind === kind)!.first
    const untouched = questions.length === 1 && !questions[0].title
    set({ kind, results: kind === 'assessment' ? 'end' : details!.results, minutes: kind === 'assessment' && !details!.minutes ? 60 : details!.minutes })
    if (untouched && !locked) setQuestions([newQuestion(first, kind === 'quant')])
  }

  const changeQuestion = (i: number, q: QuestionSpec) => setQuestions(questions.map((old, j) => (j === i ? q : old)))
  const move = (i: number, by: number) => {
    const next = [...questions]
    ;[next[i], next[i + by]] = [next[i + by], next[i]]
    setQuestions(next)
  }

  function check(): string | null {
    if (!details!.title.trim()) return 'Give the event a title.'
    if (Date.parse(details!.ends_at) <= Date.parse(details!.starts_at)) return 'The end must be after the start.'
    for (const [i, q] of questions.entries()) {
      const n = `Question ${i + 1}`
      if (!q.title.trim()) return `${n} needs a title.`
      if (q.kind === 'choice' && q.options.some((o) => !o.trim())) return `${n} has an empty option.`
      if (q.kind === 'answer' && q.accepted.some((a) => !a.trim())) return `${n} has an empty right answer.`
      if (q.kind === 'code' && q.tests.length === 0) return `${n} needs at least one hidden test.`
    }
    return questions.length ? null : 'Add at least one question.'
  }

  async function save() {
    const wrong = check()
    setProblem(wrong)
    if (wrong) return
    setSaving(true)
    try {
      const event = { ...details!, questions }
      if (id) {
        await changeEvent(id, event)
        go(`#/platform/${id}`)
      } else {
        go(`#/platform/${(await createEvent(event)).id}`)
      }
    } catch (error) {
      setProblem((error as Error).message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <>
      <header className="apps-top">
        <button type="button" className="back" onClick={() => go(id ? `#/platform/${id}` : '#/platform')}>← Back</button>
        <h1>{id ? 'Change the event' : 'Organize an event'}</h1>
      </header>

      <section className="editor-box" aria-label="The event">
        <fieldset className="kind-pick">
          <legend>Label</legend>
          {KINDS.map((k) => (
            <label key={k.kind} className={details.kind === k.kind ? 'picked' : ''}>
              <input type="radio" name="kind" checked={details.kind === k.kind} onChange={() => changeKind(k.kind)} />
              <strong>{k.name}</strong>
            </label>
          ))}
        </fieldset>
        <p className="editor-hint">{kindInfo.about}</p>
        <label className="field">
          Title
          <input value={details.title} maxLength={120} placeholder="Weekly contest 1" onChange={(e) => set({ title: e.target.value })} />
        </label>
        <label className="field">
          Description <small>rules, prizes, anything people should know</small>
          <textarea rows={3} value={details.about} maxLength={5000} onChange={(e) => set({ about: e.target.value })} />
        </label>
        <div className="field-row">
          <label className="field">
            Starts
            <input type="datetime-local" value={toInput(details.starts_at)}
              onChange={(e) => e.target.value && set({ starts_at: new Date(e.target.value).toISOString() })} />
          </label>
          <label className="field">
            Ends
            <input type="datetime-local" value={toInput(details.ends_at)}
              onChange={(e) => e.target.value && set({ ends_at: new Date(e.target.value).toISOString() })} />
          </label>
          <label className="field">
            Time for each person <small>minutes, optional</small>
            <input type="number" min={1} max={1440} value={details.minutes ?? ''} placeholder="Until the end"
              onChange={(e) => set({ minutes: e.target.value ? Math.max(1, Math.min(1440, Number(e.target.value))) : null })} />
          </label>
        </div>
        <div className="field-row">
          <label className="field">
            Show marks and the leaderboard
            <select value={details.results} onChange={(e) => set({ results: e.target.value as 'now' | 'end' })}>
              <option value="now">At once, after each answer</option>
              <option value="end">Only when the event ends</option>
            </select>
          </label>
          <label className="check">
            <input type="checkbox" checked={details.listed} onChange={(e) => set({ listed: e.target.checked })} />
            Show in the public list <small>(otherwise only people with the link find it)</small>
          </label>
        </div>
        <fieldset className="proctor-settings">
          <legend>Proctoring <small>off unless you turn it on</small></legend>
          <label className="check">
            <input type="checkbox" checked={details.proctoring.camera}
              onChange={(e) => set({ proctoring: { ...details.proctoring, camera: e.target.checked } })} />
            Camera <small>a small photo of each person about once a minute, which only you see</small>
          </label>
          <label className="check">
            <input type="checkbox" checked={details.proctoring.microphone}
              onChange={(e) => set({ proctoring: { ...details.proctoring, microphone: e.target.checked } })} />
            Microphone <small>notes long loud sound or talking; no sound is recorded</small>
          </label>
          <label className="check">
            <input type="checkbox" checked={details.proctoring.screen}
              onChange={(e) => set({ proctoring: { ...details.proctoring, screen: e.target.checked } })} />
            Tab switches and full screen <small>notes leaving the test page, switching apps, leaving full screen and pasting</small>
          </label>
          <small className="editor-hint">People see which checks are on and must agree before they start.</small>
        </fieldset>
      </section>

      <section className="editor-questions" aria-label="Questions">
        <h2>Questions</h2>
        {locked && (
          <p className="apps-said">
            {started} {started === 1 ? 'person has' : 'people have'} started, so the questions can no longer change.
            You can still change the title, the times and the description.
          </p>
        )}
        {questions.map((q, i) => (
          <QuestionEditor
            key={i} number={i + 1} question={q} locked={locked} quant={details.kind === 'quant'}
            onChange={(next) => changeQuestion(i, next)}
            onMove={(by) => move(i, by)} first={i === 0} last={i === questions.length - 1}
            onRemove={() => setQuestions(questions.filter((_, j) => j !== i))}
          />
        ))}
        {!locked && details.kind !== 'hackathon' && (
          <Generate key={details.kind} eventKind={details.kind} title={details.title} onAdd={(made) => {
            // An empty first question is replaced; otherwise the new ones come after.
            const blank = questions.length === 1 && !questions[0].title.trim()
            setQuestions([...(blank ? [] : questions), ...made])
          }} />
        )}
        {!locked && (
          <div className="add-question">
            Add a question:
            {QUESTION_KINDS.map((k) => (
              <button key={k.kind} type="button" onClick={() => setQuestions([...questions, newQuestion(k.kind, details.kind === 'quant')])}>
                + {k.name}
              </button>
            ))}
          </div>
        )}
      </section>

      {problem && <p className="form-problem" role="alert">{problem}</p>}
      <div className="editor-save">
        <button type="button" className="platform-new" disabled={saving} onClick={() => void save()}>
          {saving ? 'Saving…' : id ? 'Save changes' : 'Create the event'}
        </button>
      </div>
    </>
  )
}

type QuestionProps = {
  number: number; question: QuestionSpec; locked: boolean; quant: boolean; first: boolean; last: boolean
  onChange: (q: QuestionSpec) => void; onMove: (by: number) => void; onRemove: () => void
}

function QuestionEditor({ number, question: q, locked, quant, first, last, onChange, onMove, onRemove }: QuestionProps) {
  const name = QUESTION_KINDS.find((k) => k.kind === q.kind)!.name
  return (
    <fieldset className="question-edit" disabled={locked}>
      <legend>
        {number}. {name}
      </legend>
      <div className="question-tools">
        <button type="button" disabled={first} onClick={() => onMove(-1)} aria-label="Move up">↑</button>
        <button type="button" disabled={last} onClick={() => onMove(1)} aria-label="Move down">↓</button>
        <button type="button" onClick={onRemove}>Remove</button>
      </div>
      <div className="field-row">
        <label className="field grow">
          Title
          <input value={q.title} maxLength={200} onChange={(e) => onChange({ ...q, title: e.target.value })} />
        </label>
        <label className="field small">
          Marks
          <input type="number" min={0.5} max={1000} step={0.5} value={q.points}
            onChange={(e) => onChange({ ...q, points: Number(e.target.value) || 1 })} />
        </label>
        {(q.kind === 'choice' || q.kind === 'answer') && (
          <label className="field small">
            Minus if wrong
            <input type="number" min={0} max={1000} step={0.25} value={q.minus}
              onChange={(e) => onChange({ ...q, minus: Math.max(0, Number(e.target.value) || 0) })} />
          </label>
        )}
      </div>
      <label className="field">
        {q.kind === 'code' ? 'Problem statement' : 'Question'} <small>optional for short questions</small>
        <textarea rows={q.kind === 'code' ? 6 : 2} value={q.body} maxLength={10000} onChange={(e) => onChange({ ...q, body: e.target.value })} />
      </label>
      {q.kind === 'choice' && <ChoiceFields q={q} onChange={onChange} />}
      {q.kind === 'answer' && <AnswerFields q={q} quant={quant} onChange={onChange} />}
      {q.kind === 'code' && <CodeFields q={q} onChange={onChange} />}
      {q.kind === 'task' && <p className="editor-hint">People write what they made or paste a link. You give the marks on the results page.</p>}
    </fieldset>
  )
}

function ChoiceFields({ q, onChange }: { q: Extract<QuestionSpec, { kind: 'choice' }>; onChange: (q: QuestionSpec) => void }) {
  const group = useId()
  const toggle = (i: number) => {
    if (!q.multiple) return onChange({ ...q, correct: [i] })
    const correct = q.correct.includes(i) ? q.correct.filter((c) => c !== i) : [...q.correct, i]
    onChange({ ...q, correct: correct.length ? correct : [i] })
  }
  const remove = (i: number) => {
    const options = q.options.filter((_, j) => j !== i)
    const correct = q.correct.filter((c) => c !== i).map((c) => (c > i ? c - 1 : c))
    onChange({ ...q, options, correct: correct.length ? correct : [0] })
  }
  return (
    <div className="options-edit">
      <label className="check">
        <input type="checkbox" checked={q.multiple}
          onChange={(e) => onChange({ ...q, multiple: e.target.checked, correct: e.target.checked ? q.correct : [q.correct[0] ?? 0] })} />
        More than one option can be right
      </label>
      {q.options.map((option, i) => (
        <div key={i} className="option-edit">
          <input type={q.multiple ? 'checkbox' : 'radio'} name={group} checked={q.correct.includes(i)}
            onChange={() => toggle(i)} aria-label={`Option ${i + 1} is right`} title="Mark as right" />
          <input value={option} maxLength={500} placeholder={`Option ${i + 1}`}
            onChange={(e) => onChange({ ...q, options: q.options.map((o, j) => (j === i ? e.target.value : o)) })} />
          {q.options.length > 2 && <button type="button" onClick={() => remove(i)} aria-label={`Remove option ${i + 1}`}>✕</button>}
        </div>
      ))}
      {q.options.length < 10 && (
        <button type="button" className="link" onClick={() => onChange({ ...q, options: [...q.options, ''] })}>+ Option</button>
      )}
      <small className="editor-hint">Tick the right {q.multiple ? 'options' : 'option'}.</small>
    </div>
  )
}

function AnswerFields({ q, quant, onChange }: { q: Extract<QuestionSpec, { kind: 'answer' }>; quant: boolean; onChange: (q: QuestionSpec) => void }) {
  return (
    <div className="options-edit">
      <label className="check">
        <input type="checkbox" checked={q.number} onChange={(e) => onChange({ ...q, number: e.target.checked })} />
        The answer is a number{quant ? '' : ' (for quant)'}
      </label>
      {q.accepted.map((a, i) => (
        <div key={i} className="option-edit">
          <input value={a} maxLength={200} inputMode={q.number ? 'decimal' : undefined}
            placeholder={i ? 'Another right answer' : q.number ? 'Right answer, such as 42' : 'Right answer'}
            onChange={(e) => onChange({ ...q, accepted: q.accepted.map((x, j) => (j === i ? e.target.value : x)) })} />
          {q.accepted.length > 1 && (
            <button type="button" onClick={() => onChange({ ...q, accepted: q.accepted.filter((_, j) => j !== i) })} aria-label="Remove">✕</button>
          )}
        </div>
      ))}
      {q.accepted.length < 20 && (
        <button type="button" className="link" onClick={() => onChange({ ...q, accepted: [...q.accepted, ''] })}>+ Another right answer</button>
      )}
      {q.number ? (
        <label className="field small">
          Allowed difference <small>such as 0.01</small>
          <input type="number" min={0} step="any" value={q.tolerance} onChange={(e) => onChange({ ...q, tolerance: Math.max(0, Number(e.target.value) || 0) })} />
        </label>
      ) : (
        <small className="editor-hint">Capital letters and extra spaces do not matter.</small>
      )}
    </div>
  )
}

function Tests({ label, tests, onChange, hidden }: { label: string; tests: Sample[]; onChange: (t: Sample[]) => void; hidden?: boolean }) {
  return (
    <div className="tests-edit">
      <h4>{label}</h4>
      {tests.map((t, i) => (
        <div key={i} className="test-edit">
          <label>Input {i + 1}<textarea rows={2} value={t.input} spellCheck={false}
            onChange={(e) => onChange(tests.map((x, j) => (j === i ? { ...x, input: e.target.value } : x)))} /></label>
          <label>Expected output<textarea rows={2} value={t.output} spellCheck={false}
            onChange={(e) => onChange(tests.map((x, j) => (j === i ? { ...x, output: e.target.value } : x)))} /></label>
          <button type="button" onClick={() => onChange(tests.filter((_, j) => j !== i))} aria-label={`Remove test ${i + 1}`}>✕</button>
        </div>
      ))}
      {tests.length < (hidden ? 50 : 10) && (
        <button type="button" className="link" onClick={() => onChange([...tests, { input: '', output: '' }])}>+ Test</button>
      )}
    </div>
  )
}

function CodeFields({ q, onChange }: { q: Extract<QuestionSpec, { kind: 'code' }>; onChange: (q: QuestionSpec) => void }) {
  const [solution, setSolution] = useState('')
  const [language, setLanguage] = useState<Language>('python')
  const [status, setStatus] = useState('')

  async function fill() {
    const inputs = [...q.samples, ...q.tests].map((t) => t.input)
    try {
      const results = await runProgram({ language, code: solution, inputs, seconds: q.seconds, onStatus: setStatus })
      const bad = results.findIndex((r) => r.verdict !== 'done')
      if (bad >= 0) {
        setStatus(`Your solution failed on ${bad < q.samples.length ? `example ${bad + 1}` : `hidden test ${bad - q.samples.length + 1}`}: ${results[bad].error || results[bad].verdict}`)
        return
      }
      const outputs = results.map((r) => r.output)
      onChange({
        ...q,
        samples: q.samples.map((t, i) => ({ ...t, output: outputs[i] })),
        tests: q.tests.map((t, i) => ({ ...t, output: outputs[q.samples.length + i] })),
      })
      setStatus('The expected outputs were filled in from your solution.')
    } catch (error) {
      setStatus((error as Error).message)
    }
  }

  return (
    <div className="code-edit">
      <p className="editor-hint">
        The program reads the input and prints the answer. Python reads with <code>input()</code>; JavaScript with{' '}
        <code>readline()</code> or the text <code>input</code>, and prints with <code>console.log</code>.
      </p>
      <div className="field-row">
        <fieldset className="check-row">
          <legend>Languages</legend>
          {LANGUAGES.map((l) => (
            <label key={l} className="check">
              <input type="checkbox" checked={q.languages.includes(l)}
                onChange={(e) => {
                  const languages = e.target.checked ? [...q.languages, l] : q.languages.filter((x) => x !== l)
                  if (languages.length) onChange({ ...q, languages })
                }} />
              {LANGUAGE_NAME[l]}
            </label>
          ))}
        </fieldset>
        <label className="field small">
          Seconds per test
          <input type="number" min={0.5} max={10} step={0.5} value={q.seconds}
            onChange={(e) => onChange({ ...q, seconds: Math.min(10, Math.max(0.5, Number(e.target.value) || 2)) })} />
        </label>
      </div>
      <Tests label="Examples (shown to everyone)" tests={q.samples} onChange={(samples) => onChange({ ...q, samples })} />
      <Tests label="Hidden tests (used for the marks; their outputs are never shown)" tests={q.tests} hidden
        onChange={(tests) => onChange({ ...q, tests })} />
      <details className="fill-outputs">
        <summary>Fill in the expected outputs from your own solution</summary>
        <select value={language} onChange={(e) => setLanguage(e.target.value as Language)} aria-label="Language of your solution">
          {LANGUAGES.map((l) => <option key={l} value={l}>{LANGUAGE_NAME[l]}</option>)}
        </select>
        <textarea className="code-area" rows={8} spellCheck={false} value={solution} placeholder="Your solution"
          onKeyDown={(e) => codeKey(e, solution, setSolution, language)} onChange={(e) => setSolution(e.target.value)} />
        <button type="button" disabled={!solution.trim() || !!status.endsWith('…')} onClick={() => void fill()}>Run it on every input</button>
        {status && <p className="editor-hint" role="status">{status}</p>}
      </details>
      <details>
        <summary>Starter code (optional)</summary>
        {q.languages.map((l) => (
          <label key={l} className="field">
            {LANGUAGE_NAME[l]}
            <textarea className="code-area" rows={4} spellCheck={false} value={q.starter[l] ?? ''}
              onKeyDown={(e) => codeKey(e, q.starter[l] ?? '', (next) => onChange({ ...q, starter: { ...q.starter, [l]: next } }), l)}
              onChange={(e) => onChange({ ...q, starter: { ...q.starter, [l]: e.target.value } })} />
          </label>
        ))}
      </details>
    </div>
  )
}
