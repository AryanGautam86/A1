import { useState } from 'react'
import { generateQuestions, type EventKind, type GeneratedQuestion, type QuestionSpec } from '../../lib/api'
import { runProgram } from './runner'

type Kind = 'choice' | 'answer' | 'code'
const KIND_NAME: Record<Kind, string> = { choice: 'Multiple choice', answer: 'Typed / number answers', code: 'Code' }
const FIRST_KINDS: Record<EventKind, Kind[]> = {
  coding: ['code'], assessment: ['choice', 'code'], quiz: ['choice'], quant: ['answer', 'choice'], hackathon: ['choice'],
}

/** The expected outputs of an AI code question, from running its solution in the sandbox. */
async function withOutputs(q: GeneratedQuestion, onStatus: (s: string) => void): Promise<QuestionSpec | null> {
  if (q.kind !== 'code') return q
  const { solution, ...question } = q
  if (!solution || question.kind !== 'code') return null
  const inputs = [...question.samples, ...question.tests].map((t) => t.input)
  const results = await runProgram({ language: 'python', code: solution.code, inputs, seconds: 5, onStatus })
  if (results.some((r) => r.verdict !== 'done')) return null
  const outputs = results.map((r) => r.output)
  return {
    ...question,
    samples: question.samples.map((t, i) => ({ ...t, output: outputs[i] })),
    tests: question.tests.map((t, i) => ({ ...t, output: outputs[question.samples.length + i] })),
  }
}

/** Questions written by the AI, added to the event for the organizer to check and change. */
export default function Generate({ eventKind, title, onAdd }: {
  eventKind: EventKind; title: string; onAdd: (questions: QuestionSpec[]) => void
}) {
  const [open, setOpen] = useState(false)
  const [topic, setTopic] = useState('')
  const [kinds, setKinds] = useState<Kind[]>(FIRST_KINDS[eventKind])
  const [count, setCount] = useState(5)
  const [difficulty, setDifficulty] = useState<'easy' | 'medium' | 'hard' | 'mixed'>('medium')
  const [busy, setBusy] = useState(false)
  const [said, setSaid] = useState('')
  const [status, setStatus] = useState('')

  async function go() {
    const about = topic.trim() || title.trim()
    if (about.length < 2) {
      setSaid('Write a topic, such as "Python basics" or "Percentages".')
      return
    }
    setBusy(true)
    setSaid('')
    setStatus('The AI is writing the questions. This can take up to a minute…')
    try {
      const found = await generateQuestions({ topic: about, kinds, count, difficulty, event_kind: eventKind })
      const ready: QuestionSpec[] = []
      let failed = 0
      for (const [i, q] of found.questions.entries()) {
        if (q.kind === 'code') setStatus(`Working out the expected outputs of code question ${i + 1}…`)
        try {
          const done = await withOutputs(q, () => undefined)
          if (done) ready.push(done)
          else failed += 1
        } catch {
          failed += 1
        }
      }
      onAdd(ready)
      const missing = found.asked - ready.length
      setSaid(
        `${ready.length} ${ready.length === 1 ? 'question was' : 'questions were'} added below. Check each one before saving.`
        + (missing > 0 ? ` ${missing} could not be used${failed ? ' (a code solution did not run)' : ''}.` : '')
        + (found.problem && missing > 0 ? ` ${found.problem}` : ''),
      )
      if (ready.length) setOpen(false)
    } catch (error) {
      setSaid((error as Error).message)
    } finally {
      setBusy(false)
      setStatus('')
    }
  }

  return (
    <div className="generate">
      {!open ? (
        <button type="button" className="generate-open" onClick={() => setOpen(true)}>✨ Generate questions with AI</button>
      ) : (
        <div className="generate-box">
          <h3>✨ Generate questions with AI</h3>
          <label className="field">
            Topic
            <input value={topic} maxLength={200} placeholder={title.trim() || 'Such as: Machine learning basics, Percentages, Arrays'}
              onChange={(e) => setTopic(e.target.value)} />
          </label>
          <div className="field-row">
            <fieldset className="check-row">
              <legend>Kinds of question</legend>
              {(Object.keys(KIND_NAME) as Kind[]).map((k) => (
                <label key={k} className="check">
                  <input type="checkbox" checked={kinds.includes(k)} onChange={(e) => {
                    const next = e.target.checked ? [...kinds, k] : kinds.filter((x) => x !== k)
                    if (next.length) setKinds(next)
                  }} />
                  {KIND_NAME[k]}
                </label>
              ))}
            </fieldset>
            <label className="field small">
              How many
              <select value={count} onChange={(e) => setCount(Number(e.target.value))}>
                {[1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((n) => <option key={n} value={n}>{n}</option>)}
              </select>
            </label>
            <label className="field small">
              Difficulty
              <select value={difficulty} onChange={(e) => setDifficulty(e.target.value as typeof difficulty)}>
                <option value="easy">Easy</option>
                <option value="medium">Medium</option>
                <option value="hard">Hard</option>
                <option value="mixed">Mixed</option>
              </select>
            </label>
          </div>
          <p className="editor-hint">
            The AI writes the questions and answers. For code questions it writes a solution, and your browser runs it to
            work out the expected outputs. AI can make mistakes, so read every question before saving.
          </p>
          <div className="generate-actions">
            <button type="button" onClick={() => setOpen(false)} disabled={busy}>Close</button>
            <button type="button" className="platform-new" onClick={() => void go()} disabled={busy}>
              {busy ? 'Generating…' : 'Generate'}
            </button>
          </div>
          {status && <p className="editor-hint" role="status">{status}</p>}
        </div>
      )}
      {said && <p className="apps-said" role="status">{said}</p>}
    </div>
  )
}
