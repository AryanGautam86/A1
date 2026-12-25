// Ten things to ask A1, in a ring around the logo. The most asked come first.
// Two of them are famous places, different ones on each visit.

import { useState, type CSSProperties, type ReactNode } from 'react'

type Idea = { label: string; ask: string; picture: ReactNode }

const icon = (color: string, body: ReactNode) => (
  <svg viewBox="0 0 24 24" aria-hidden="true" style={{ background: color }}>{body}</svg>
)
const line = { fill: 'none', stroke: '#fff', strokeWidth: 2, strokeLinecap: 'round', strokeLinejoin: 'round' } as const

// The best known first: they come up more often. Photos and credits are in public/ideas.
const FAMOUS: [label: string, name: string, photo: string][] = [
  ['Taj Mahal', 'the Taj Mahal', 'taj'],
  ['Eiffel Tower', 'the Eiffel Tower', 'eiffel'],
  ['India Gate', 'India Gate', 'indiagate'],
  ['Statue of Liberty', 'the Statue of Liberty', 'liberty'],
  ['Great Wall', 'the Great Wall of China', 'wall'],
  ['Burj Khalifa', 'the Burj Khalifa', 'burj'],
  ['Tower of Pisa', 'the Leaning Tower of Pisa', 'pisa'],
  ['Colosseum', 'the Colosseum in Rome', 'colosseum'],
  ['Pyramids', 'the Pyramids of Giza', 'pyramids'],
  ['Golden Temple', 'the Golden Temple', 'golden'],
  ['Red Fort', 'the Red Fort', 'redfort'],
  ['Big Ben', 'Big Ben', 'bigben'],
  ['Opera House', 'the Sydney Opera House', 'opera'],
  ['Christ the Redeemer', 'Christ the Redeemer', 'christ'],
  ['Machu Picchu', 'Machu Picchu', 'machu'],
  ['Petra', 'Petra', 'petra'],
]

/** Two different places. The first in the list is chosen about four times as often as the last. */
function choosePlaces(random = Math.random): Idea[] {
  const weights = FAMOUS.map((_, i) => 4 - (3 * i) / (FAMOUS.length - 1))
  const chosen: number[] = []
  while (chosen.length < 2) {
    let left = random() * weights.reduce((sum, w, i) => sum + (chosen.includes(i) ? 0 : w), 0)
    const i = weights.findIndex((w, j) => !chosen.includes(j) && (left -= w) < 0)
    chosen.push(i === -1 ? FAMOUS.findIndex((_, j) => !chosen.includes(j)) : i)
  }
  return chosen.map((i) => {
    const [label, name, photo] = FAMOUS[i]
    return { label, ask: `show me ${name}`, picture: <img src={`/ideas/${photo}.jpg`} alt="" /> }
  })
}

const IDEAS: (Idea | 'place')[] = [
  {
    label: 'Play a song', ask: 'play Kesariya on YouTube',
    picture: icon('#ff0033', <><rect x="3" y="6" width="18" height="12" rx="4" fill="#fff" /><path d="m10 9 5 3-5 3z" fill="#ff0033" /></>),
  },
  {
    label: '10-min timer', ask: 'set a timer for 10 minutes',
    picture: icon('#f59e0b', <g {...line}><circle cx="12" cy="13" r="7" /><path d="M12 13V9.5M10 3h4" /></g>),
  },
  {
    label: 'Latest news', ask: 'what is the latest news?',
    picture: icon('#2563eb', <g {...line}><rect x="4" y="5" width="16" height="14" rx="2" /><path d="M8 9h8M8 12h8M8 15h5" /></g>),
  },
  'place',
  {
    label: 'WhatsApp', ask: 'open WhatsApp',
    picture: icon('#25d366', <g {...line}><path d="M5 19l1.2-3.6A7 7 0 1 1 9 18.4z" /><path d="M10 10c0 2 2 4 4 4" /></g>),
  },
  {
    label: 'Café near me', ask: 'find a café near me',
    picture: icon('#ef4444', <g {...line}><path d="M12 21s-6-5.5-6-10a6 6 0 0 1 12 0c0 4.5-6 10-6 10z" /><circle cx="12" cy="11" r="2" /></g>),
  },
  'place',
  {
    label: 'Volume up', ask: 'turn the volume up',
    picture: icon('#8b5cf6', <g {...line}><path d="M4 10v4h4l5 4V6L8 10z" /><path d="M16 9a4 4 0 0 1 0 6M18.5 6.5a7.5 7.5 0 0 1 0 11" /></g>),
  },
  {
    label: 'Battery', ask: 'how much battery is left?',
    picture: icon('#10b981', <g {...line}><rect x="3" y="8" width="16" height="8" rx="2" /><path d="M21 11v2M6 11v2M9 11v2M12 11v2" /></g>),
  },
  {
    label: 'Settings', ask: 'open Settings',
    picture: icon('#64748b', <g {...line}><circle cx="12" cy="12" r="3" /><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6l1.4 1.4M17 17l1.4 1.4M5.6 18.4 7 17M17 7l1.4-1.4" /></g>),
  },
]

// Places around the logo, leaving out the bottom where the words are. The most asked get the
// places at the top, then the next ones lower down, left before right.
const PLACES = IDEAS.map((_, i) => {
  const angle = ((130 + (i * 280) / (IDEAS.length - 1)) * Math.PI) / 180
  return { x: Math.cos(angle), y: Math.sin(angle) }
}).sort((a, b) => Math.round(a.y * 100) - Math.round(b.y * 100) || a.x - b.x)

type Props = { open: boolean; onAsk: (text: string) => void }

export default function Ideas({ open, onAsk }: Props) {
  // Chosen once for each visit, so that they do not change while the ring is open.
  const [ideas] = useState(() => {
    const places = choosePlaces()
    return IDEAS.map((idea) => (idea === 'place' ? places.shift()! : idea))
  })
  return (
    <ul className={`ideas ${open ? 'open' : ''}`} aria-label="Things to ask A1" inert={!open}>
      {ideas.map((idea, i) => {
        const { x, y } = PLACES[i]
        return (
          <li
            key={idea.label}
            style={{ '--x': x.toFixed(3), '--y': y.toFixed(3), '--i': i } as CSSProperties}
          >
            <button
              type="button" onClick={() => onAsk(idea.ask)} title={`“A1, ${idea.ask}”`}
              data-track={`voice:idea:${idea.label.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`}
            >
              <span className="picture">{idea.picture}</span>
              <span className="label">{idea.label}</span>
            </button>
          </li>
        )
      })}
    </ul>
  )
}
