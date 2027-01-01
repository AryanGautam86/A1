import type { EventKind, Proctoring, QuestionSpec } from '../../lib/api'

/** The labels of Platform mode, in the order they are shown. */
export const KINDS: { kind: EventKind; name: string; about: string; first: QuestionSpec['kind'] }[] = [
  { kind: 'coding', name: 'Coding contest', about: 'Timed coding problems checked on hidden tests, with a leaderboard.', first: 'code' },
  { kind: 'assessment', name: 'Online assessment', about: 'A timed test that mixes multiple choice and coding, like a company OA.', first: 'choice' },
  { kind: 'quiz', name: 'Quiz', about: 'Multiple choice and typed answers, marked at once.', first: 'choice' },
  { kind: 'quant', name: 'Quant', about: 'Aptitude and maths: number answers and multiple choice, with minus marks if you like.', first: 'answer' },
  { kind: 'hackathon', name: 'Hackathon / other', about: 'People send their work or its link, and you give the marks.', first: 'task' },
]

export const kindName = (kind: EventKind) => KINDS.find((k) => k.kind === kind)?.name ?? kind

export const QUESTION_KINDS: { kind: QuestionSpec['kind']; name: string }[] = [
  { kind: 'choice', name: 'Multiple choice' },
  { kind: 'answer', name: 'Typed answer' },
  { kind: 'code', name: 'Code' },
  { kind: 'task', name: 'Work to send (marked by you)' },
]

export function newQuestion(kind: QuestionSpec['kind'], quant = false): QuestionSpec {
  switch (kind) {
    case 'choice':
      return { kind, title: '', body: '', points: quant ? 4 : 10, options: ['', ''], correct: [0], multiple: false, minus: quant ? 1 : 0 }
    case 'answer':
      return { kind, title: '', body: '', points: quant ? 4 : 10, accepted: [''], number: quant, tolerance: 0, minus: 0 }
    case 'code':
      return {
        kind, title: '', body: '', points: 100, samples: [{ input: '', output: '' }], tests: [{ input: '', output: '' }],
        languages: ['python', 'javascript'], starter: {}, seconds: 2,
      }
    case 'task':
      return { kind, title: '', body: '', points: 100 }
  }
}

export type Phase = 'soon' | 'live' | 'ended'

export function phase(startsAt: string, endsAt: string, now = Date.now()): Phase {
  if (now < Date.parse(startsAt)) return 'soon'
  return now < Date.parse(endsAt) ? 'live' : 'ended'
}

export const PHASE_NAME: Record<Phase, string> = { soon: 'Coming up', live: 'Live now', ended: 'Ended' }

export const when = (at: string) =>
  new Date(at).toLocaleString(undefined, { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })

/** "2 h 05 min", "4 min 09 s" */
export function left(ms: number) {
  const s = Math.max(0, Math.floor(ms / 1000))
  const d = Math.floor(s / 86400), h = Math.floor((s % 86400) / 3600), m = Math.floor((s % 3600) / 60)
  if (d) return `${d} d ${h} h`
  if (h) return `${h} h ${String(m).padStart(2, '0')} min`
  return `${m} min ${String(s % 60).padStart(2, '0')} s`
}

export const points = (n: number) => `${Number.isInteger(n) ? n : n.toFixed(2)} ${Math.abs(n) === 1 ? 'mark' : 'marks'}`

/** Proctoring is on when the organizer turned on at least one check. */
export const anyCheck = (p?: Proctoring | null) => Boolean(p && (p.camera || p.microphone || p.screen))

export function checksText(p: Proctoring) {
  return [p.camera && 'camera', p.microphone && 'microphone', p.screen && 'tab switches and full screen']
    .filter(Boolean).join(', ')
}

/** A1's own confirmation boxes take the focus; proctoring must not count them as leaving. */
export const ownDialog = { open: false }
export function confirmOwn(text: string) {
  ownDialog.open = true
  try {
    return confirm(text)
  } finally {
    setTimeout(() => (ownDialog.open = false), 800)
  }
}
