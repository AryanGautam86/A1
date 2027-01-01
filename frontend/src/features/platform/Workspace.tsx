import { useState, type KeyboardEvent } from 'react'
import { sendPractice, type Marked, type PracticeProblem } from '../../lib/api'
import { LANGUAGES, LANGUAGE_NAME, runProgram, sameOutput, type Language, type RunResult } from './runner'

type Case = { input: string; expected?: string }
type Shown =
  | { kind: 'run'; results: RunResult[]; cases: Case[] }
  | { kind: 'submit'; marked: Marked; total: number; slow: boolean }
  | { kind: 'problem'; text: string }

const LEVEL_NAME = { easy: 'Easy', medium: 'Medium', hard: 'Hard' }
const draftKey = (slug: string, language: Language) => `a1-practice-${slug}-${language}`

const STARTER: Record<Language, string> = {
  python: '# Read the input with input(), print the answer with print().\n',
  javascript: '// Read the input with readline() (one line each time), print with console.log().\n',
  cpp: '#include <bits/stdc++.h>\nusing namespace std;\n\nint main() {\n    // Read the input with cin, print the answer with cout.\n\n    return 0;\n}\n',
  c: '#include <stdio.h>\n\nint main(void) {\n    // Read the input with scanf, print the answer with printf.\n\n    return 0;\n}\n',
}

/** A practice problem: the statement on the left; the code, the test cases and the results on the right. */
export default function Workspace({ slug, problem, topicName, patternName, onSolved }: {
  slug: string; problem: PracticeProblem; topicName: (topic: string) => string; patternName: (key: string) => string
  onSolved: () => void
}) {
  const saved = problem.answer
  const [language, setLanguage] = useState<Language>(saved?.language ?? 'python')
  const startCode = (l: Language) =>
    localStorage.getItem(draftKey(slug, l)) ?? (saved?.language === l ? saved.code : undefined) ?? STARTER[l]
  const [code, setCode] = useState(() => startCode(language))
  const [cases, setCases] = useState<Case[]>(() => (problem.samples ?? []).map((s) => ({ input: s.input, expected: s.output })))
  const [at, setAt] = useState(0)
  const [tab, setTab] = useState<'cases' | 'result'>('cases')
  const [shown, setShown] = useState<Shown | null>(null)
  const [status, setStatus] = useState('')
  const [sending, setSending] = useState(false)
  const busy = sending || status.endsWith('…')
  const seconds = problem.seconds ?? 2

  const edit = (next: string) => {
    setCode(next)
    try {
      localStorage.setItem(draftKey(slug, language), next)
    } catch {
      // Full storage: the draft stays only on the page.
    }
  }

  const keys = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
      e.preventDefault()
      void run()
      return
    }
    if (e.key !== 'Tab' || e.shiftKey) return
    e.preventDefault()
    const area = e.currentTarget
    const { selectionStart: s, selectionEnd: end } = area
    edit(code.slice(0, s) + '    ' + code.slice(end))
    requestAnimationFrame(() => area.setSelectionRange(s + 4, s + 4))
  }

  async function run() {
    if (busy || !code.trim()) return
    setTab('result')
    try {
      const results = await runProgram({ language, code, inputs: cases.map((c) => c.input), seconds, onStatus: setStatus })
      setShown({ kind: 'run', results, cases: cases.map((c) => ({ ...c })) })
    } catch (error) {
      setShown({ kind: 'problem', text: (error as Error).message })
    }
  }

  async function submit() {
    if (busy || !code.trim()) return
    setTab('result')
    try {
      const results = await runProgram({ language, code, inputs: problem.inputs ?? [], seconds, onStatus: setStatus })
      setSending(true)
      const marked = await sendPractice(slug, { language, code, outputs: results.map((r) => r.output) })
      setShown({ kind: 'submit', marked, total: problem.inputs?.length ?? 0, slow: results.some((r) => r.verdict === 'time') })
      if (marked.verdict === 'Accepted') onSolved()
    } catch (error) {
      setShown({ kind: 'problem', text: (error as Error).message })
    } finally {
      setSending(false)
    }
  }

  const changeCase = (input: string) => setCases(cases.map((c, i) => (i === at ? { input } : c)))
  const addCase = () => {
    setCases([...cases, { input: cases[at]?.input ?? '' }])
    setAt(cases.length)
  }
  const removeCase = (i: number) => {
    setCases(cases.filter((_, j) => j !== i))
    setAt(Math.max(0, Math.min(at, cases.length - 2)))
  }

  return (
    <div className="workspace">
      <section className="work-left" aria-label="Problem">
        <h1>{problem.title}</h1>
        <p className="work-tags">
          <span className={`practice-level level-${problem.difficulty}`}>{LEVEL_NAME[problem.difficulty]}</span>
          {problem.topics.map((t) => <span key={t} className="work-topic">{topicName(t)}</span>)}
          {problem.solved && <span className="practice-mark solved">✓ Solved</span>}
        </p>
        {problem.patterns?.length > 0 && (
          <details className="work-patterns">
            <summary>Show the pattern (a hint)</summary>
            <p>{problem.patterns.map(patternName).join(' · ')}</p>
          </details>
        )}
        <Statement text={problem.body} />
        {(problem.samples ?? []).map((s, i) => (
          <div key={i} className="work-example">
            <h4>Example {i + 1}</h4>
            <div className="sample">
              <div><small>Input</small><pre>{s.input || ' '}</pre></div>
              <div><small>Output</small><pre>{s.output || ' '}</pre></div>
            </div>
          </div>
        ))}
        <p className="editor-hint">
          {problem.inputs?.length ?? 0} hidden tests check your answer when you submit. Each may take up to {seconds} seconds.
        </p>
      </section>

      <section className="work-right" aria-label="Your code">
        <div className="work-bar">
          <select value={language} aria-label="Language" onChange={(e) => {
            const l = e.target.value as Language
            setLanguage(l)
            setCode(startCode(l))
          }}>
            {LANGUAGES.map((l) => <option key={l} value={l}>{LANGUAGE_NAME[l]}</option>)}
          </select>
          <button type="button" className="work-reset" title="Start again with an empty program" onClick={() => {
            if (confirm('Clear your code for this problem?')) edit(STARTER[language])
          }}>Reset</button>
          <span className="work-spacer" />
          <button type="button" disabled={busy || !code.trim()} onClick={() => void run()} title="Ctrl + Enter">▶ Run</button>
          <button type="button" className="platform-new" disabled={busy || !code.trim()} onClick={() => void submit()}>
            {sending ? 'Sending…' : 'Submit'}
          </button>
        </div>
        <textarea className="code-area work-editor" spellCheck={false} value={code} aria-label="Your code"
          onKeyDown={keys} onChange={(e) => edit(e.target.value)} />

        <div className="work-panel">
          <div className="work-tabs" role="tablist">
            <button type="button" role="tab" aria-selected={tab === 'cases'} onClick={() => setTab('cases')}>Test cases</button>
            <button type="button" role="tab" aria-selected={tab === 'result'} onClick={() => setTab('result')}>Result</button>
            {status && <span className="editor-hint" role="status">{status}</span>}
          </div>
          {tab === 'cases' ? (
            <div className="work-cases">
              <div className="case-tabs">
                {cases.map((_, i) => (
                  <span key={i} className={`case-tab${i === at ? ' on' : ''}`}>
                    <button type="button" onClick={() => setAt(i)}>Case {i + 1}</button>
                    {cases.length > 1 && <button type="button" className="case-x" aria-label={`Remove case ${i + 1}`} onClick={() => removeCase(i)}>×</button>}
                  </span>
                ))}
                {cases.length < 8 && <button type="button" className="case-add" onClick={addCase} aria-label="Add a test case">+</button>}
              </div>
              {cases[at] && (
                <>
                  <label className="field">
                    Input
                    <textarea className="code-area" rows={Math.min(8, Math.max(3, cases[at].input.split('\n').length + 1))}
                      spellCheck={false} value={cases[at].input} onChange={(e) => changeCase(e.target.value)} />
                  </label>
                  {cases[at].expected !== undefined ? (
                    <div className="field">Expected output<pre>{cases[at].expected || ' '}</pre></div>
                  ) : (
                    <p className="editor-hint">Your own case: Run shows what your program prints.</p>
                  )}
                </>
              )}
            </div>
          ) : (
            <Result shown={shown} />
          )}
        </div>
      </section>
    </div>
  )
}

function Result({ shown }: { shown: Shown | null }) {
  const [at, setAt] = useState(0)
  if (!shown) return <p className="editor-hint work-empty">Run your code to see the result here.</p>
  if (shown.kind === 'problem') return <pre className="run-error work-empty">{shown.text}</pre>
  if (shown.kind === 'submit') {
    const { marked, total } = shown
    const good = marked.verdict === 'Accepted'
    return (
      <div className="work-verdict">
        <p className={`verdict ${good ? 'good' : 'bad'}`}>{good ? `Accepted · all ${total} hidden tests passed` : marked.verdict}</p>
        {marked.note && <p className="editor-hint">{marked.note}</p>}
        {shown.slow && <p className="editor-hint">A test took longer than the time allowed, so it counts as failed.</p>}
        {!good && <p className="editor-hint">The hidden tests are not shown. Think about edge cases: the smallest input, repeated values, the largest sizes.</p>}
      </div>
    )
  }
  const { results, cases } = shown
  const right = (i: number) => results[i].verdict === 'done' && cases[i].expected !== undefined && sameOutput(results[i].output, cases[i].expected!)
  const all = cases.every((c, i) => c.expected === undefined || right(i)) && results.every((r) => r.verdict === 'done')
  const pick = Math.min(at, results.length - 1)
  const r = results[pick]
  const c = cases[pick]
  return (
    <div className="work-run">
      <p className={`verdict ${all ? 'good' : 'bad'}`}>{all ? 'Your output matches' : 'Not yet right'}</p>
      <div className="case-tabs">
        {results.map((_, i) => (
          <span key={i} className={`case-tab${i === pick ? ' on' : ''} ${cases[i].expected === undefined ? '' : right(i) ? 'pass' : 'fail'}`}>
            <button type="button" onClick={() => setAt(i)}>
              {cases[i].expected === undefined ? '' : right(i) ? '✓ ' : '✗ '}Case {i + 1}
            </button>
          </span>
        ))}
      </div>
      {r && (
        <div className="work-case-result">
          <div className="field">Input<pre>{c.input || ' '}</pre></div>
          <div className="field">Your output <small>· {r.verdict === 'time' ? 'too slow' : `${r.ms} ms`}</small><pre>{r.output || ' '}</pre></div>
          {c.expected !== undefined && <div className="field">Expected<pre>{c.expected || ' '}</pre></div>}
          {r.error && <pre className="run-error">{r.error}</pre>}
        </div>
      )}
    </div>
  )
}

/** The statement, with its "Input", "Output", "Constraints" parts as small headings. */
export function Statement({ text }: { text: string }) {
  const parts = text.split(/\n\n(?=(?:Input|Output|Constraints|Example 1 explained)\n)/)
  return (
    <div className="statement">
      {parts.map((part, i) => {
        const [first, ...rest] = part.split('\n')
        if (i === 0) return <p key={i} className="event-about">{part}</p>
        return (
          <section key={i}>
            <h4>{first === 'Example 1 explained' ? 'Example 1, explained' : first}</h4>
            <p className="event-about">{rest.join('\n')}</p>
          </section>
        )
      })}
    </div>
  )
}
