import { useEffect, useMemo, useState } from 'react'
import { getPractice, listPractice, type Pattern, type PracticeItem, type PracticeProblem } from '../../lib/api'
import { go } from '../../lib/route'
import Workspace from './Workspace'

const LEVELS = ['easy', 'medium', 'hard'] as const
const LEVEL_NAME = { easy: 'Easy', medium: 'Medium', hard: 'Hard' }

// The study path, from the first topics to the last. A problem belongs to the step of its
// first topic.
const PATH: { name: string; topics: string[] }[] = [
  { name: 'Arrays and hashing', topics: ['arrays', 'hashing', 'sorting'] },
  { name: 'Strings', topics: ['strings'] },
  { name: 'Prefix sums and matrix', topics: ['prefix-sums', 'matrix'] },
  { name: 'Two pointers', topics: ['two-pointers'] },
  { name: 'Sliding window', topics: ['sliding-window'] },
  { name: 'Stack and queue', topics: ['stack', 'queue'] },
  { name: 'Binary search', topics: ['binary-search'] },
  { name: 'Linked list', topics: ['linked-list'] },
  { name: 'Intervals', topics: ['intervals'] },
  { name: 'Trees', topics: ['trees', 'recursion'] },
  { name: 'Binary search tree', topics: ['bst'] },
  { name: 'Trie', topics: ['trie'] },
  { name: 'Heap', topics: ['heap'] },
  { name: 'Backtracking', topics: ['backtracking'] },
  { name: 'Graphs', topics: ['graphs', 'union-find'] },
  { name: 'Dynamic programming', topics: ['dp'] },
  { name: 'Greedy', topics: ['greedy'] },
  { name: 'Bits and math', topics: ['bits', 'math'] },
]
const stepOf = (item: PracticeItem) => {
  const found = PATH.findIndex((s) => s.topics.includes(item.topics[0]))
  return found >= 0 ? found : PATH.length - 1
}

/** Practice: A1's own problems in the usual interview topics, as a path from start to end. */
export function PracticeList() {
  const [items, setItems] = useState<PracticeItem[] | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const [level, setLevel] = useState<PracticeItem['difficulty'] | null>(null)
  const [status, setStatus] = useState<'' | 'solved' | 'unsolved'>('')
  const [search, setSearch] = useState('')
  const [closed, setClosed] = useState<Set<string>>(new Set())
  const [patterns, setPatterns] = useState<Pattern[]>([])
  const [view, setView] = useState<'topic' | 'pattern'>(() => (localStorage.getItem('a1-practice-view') === 'pattern' ? 'pattern' : 'topic'))
  const chooseView = (next: 'topic' | 'pattern') => {
    setView(next)
    setClosed(new Set())
    localStorage.setItem('a1-practice-view', next)
  }

  useEffect(() => {
    let current = true
    listPractice().then(
      (found) => {
        if (!current) return
        setItems(found.problems)
        setPatterns(found.patterns ?? [])
      },
      (error: Error) => current && setProblem(error.message),
    )
    return () => {
      current = false
    }
  }, [])

  const steps = useMemo(() => {
    const grouped = PATH.map(() => [] as PracticeItem[])
    for (const item of items ?? []) grouped[stepOf(item)].push(item)
    for (const list of grouped) list.sort((a, b) => LEVELS.indexOf(a.difficulty) - LEVELS.indexOf(b.difficulty))
    return grouped
  }, [items])

  // Both views are a list of sections: the steps of the topic path, or the patterns by family.
  const sections = useMemo(() => {
    const byLevel = (list: PracticeItem[]) =>
      [...list].sort((a, b) => LEVELS.indexOf(a.difficulty) - LEVELS.indexOf(b.difficulty))
    if (view === 'topic') {
      return PATH.map((step, n) => ({ key: step.name, number: String(n + 1), name: step.name, note: '', family: '', items: steps[n] }))
    }
    return patterns.map((pattern, n) => ({
      key: pattern.key, number: String(n + 1), name: pattern.name, note: pattern.when, family: pattern.family,
      items: byLevel((items ?? []).filter((i) => i.patterns?.includes(pattern.key))),
    }))
  }, [view, steps, patterns, items])

  const words = search.trim().toLowerCase()
  const fits = (i: PracticeItem) =>
    (!level || i.difficulty === level) && (!status || (status === 'solved') === (i.status === 'solved'))
    && (!words || i.title.toLowerCase().includes(words))
  const solved = (items ?? []).filter((i) => i.status === 'solved').length
  const filtering = Boolean(level || status || words)

  return (
    <>
      <header className="apps-top">
        <button type="button" className="back" onClick={() => go('#/platform')}>← Back</button>
        <h1>Practice problems</h1>
        <input type="search" className="apps-search" placeholder="Search problems" aria-label="Search problems"
          value={search} onChange={(e) => setSearch(e.target.value)} />
      </header>
      {items && (
        <div className="practice-progress">
          <p className="platform-intro">
            {items.length} data structures and algorithms problems, from the first topics to the last. Each has a code
            editor, test cases you can change, and hidden tests.
          </p>
          <div className="progress-bar" role="progressbar" aria-valuemin={0} aria-valuemax={items.length} aria-valuenow={solved}
            aria-label="Problems solved">
            <span style={{ width: `${(100 * solved) / Math.max(1, items.length)}%` }} />
          </div>
          <span className="progress-text">{solved} of {items.length} solved</span>
        </div>
      )}
      <div className="practice-filters">
        <div className="platform-which" role="group" aria-label="Difficulty">
          <button type="button" aria-pressed={level === null} onClick={() => setLevel(null)}>All</button>
          {LEVELS.map((l) => (
            <button key={l} type="button" className={`level-${l}`} aria-pressed={level === l} onClick={() => setLevel(level === l ? null : l)}>
              {LEVEL_NAME[l]}
            </button>
          ))}
        </div>
        <select value={status} onChange={(e) => setStatus(e.target.value as typeof status)} aria-label="Solved or not">
          <option value="">Solved and unsolved</option>
          <option value="unsolved">Not solved yet</option>
          <option value="solved">Solved</option>
        </select>
        <div className="platform-which view-switch" role="group" aria-label="How to list the problems">
          <button type="button" aria-pressed={view === 'topic'} onClick={() => chooseView('topic')}>By topic</button>
          <button type="button" aria-pressed={view === 'pattern'} onClick={() => chooseView('pattern')}>Pattern-wise</button>
        </div>
        <span className="work-spacer" />
        <button type="button" className="link" onClick={() => setClosed(closed.size ? new Set() : new Set(sections.map((x) => x.key)))}>
          {closed.size ? 'Open every topic' : 'Close every topic'}
        </button>
      </div>
      {problem && <p className="apps-note">{problem}</p>}
      {!items && !problem && <p className="apps-note">Finding the problems…</p>}
      {items && (
        <div className="practice-path">
          {sections.map((section, n) => {
            const all = section.items
            const shown = all.filter(fits)
            if (!all.length || (filtering && !shown.length)) return null
            const done = all.filter((i) => i.status === 'solved').length
            const open = filtering || !closed.has(section.key)
            const newFamily = section.family && section.family !== sections[n - 1]?.family
            return (
              <section key={section.key} className="path-step">
                {newFamily && <h2 className="pattern-family">{section.family}</h2>}
                <button type="button" className="path-head" aria-expanded={open} onClick={() => {
                  const next = new Set(closed)
                  if (next.has(section.key)) next.delete(section.key)
                  else next.add(section.key)
                  setClosed(next)
                }}>
                  <span className="path-number">{section.number}</span>
                  <span className="path-name">
                    <strong>{section.name}</strong>
                    {section.note && <small>{section.note}</small>}
                  </span>
                  <span className="path-count">{done} / {all.length}</span>
                  <span className="path-mini" aria-hidden="true"><span style={{ width: `${(100 * done) / all.length}%` }} /></span>
                  <span aria-hidden="true">{open ? '▾' : '▸'}</span>
                </button>
                {open && (
                  <ol className="practice-list">
                    {shown.map((i) => (
                      <li key={i.slug}>
                        <button type="button" onClick={() => go(`#/platform/practice/${i.slug}`)}>
                          <span className={`practice-mark ${i.status}`} aria-label={i.status === 'solved' ? 'Solved' : i.status === 'tried' ? 'Tried' : 'Not tried'}>
                            {i.status === 'solved' ? '✓' : i.status === 'tried' ? '•' : ''}
                          </span>
                          <span className="practice-title">{i.title}</span>
                          <span className={`practice-level level-${i.difficulty}`}>{LEVEL_NAME[i.difficulty]}</span>
                        </button>
                      </li>
                    ))}
                  </ol>
                )}
              </section>
            )
          })}
          {filtering && !(items ?? []).some(fits) && <p className="apps-note">No problem matches.</p>}
        </div>
      )}
    </>
  )
}

export function PracticeProblemPage({ slug }: { slug: string }) {
  const [found, setFound] = useState<PracticeProblem | null>(null)
  const [topics, setTopics] = useState<Record<string, string>>({})
  const [patternNames, setPatternNames] = useState<Record<string, string>>({})
  const [problem, setProblem] = useState<string | null>(null)

  useEffect(() => {
    let current = true
    getPractice(slug).then(
      (p) => current && setFound(p),
      (error: Error) => current && setProblem(error.message),
    )
    listPractice().then((list) => {
      if (!current) return
      setTopics(list.topics)
      setPatternNames(Object.fromEntries((list.patterns ?? []).map((p) => [p.key, p.name])))
    }, () => undefined)
    return () => {
      current = false
    }
  }, [slug])

  return (
    <div className="practice-work">
      <header className="apps-top">
        <button type="button" className="back" onClick={() => go('#/platform/practice')}>← All problems</button>
      </header>
      {found ? (
        <Workspace key={slug} slug={slug} problem={found} topicName={(t) => topics[t] ?? t}
          patternName={(k) => patternNames[k] ?? k}
          onSolved={() => setFound((old) => old && { ...old, solved: true })} />
      ) : (
        <p className="apps-note">{problem ?? 'Opening the problem…'}</p>
      )}
    </div>
  )
}
