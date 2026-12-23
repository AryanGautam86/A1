// Ten things to ask A1, in a ring around the logo. The most asked come first.

import type { CSSProperties, ReactNode } from 'react'

type Idea = { label: string; ask: string; picture: ReactNode }

const icon = (color: string, body: ReactNode) => (
  <svg viewBox="0 0 24 24" aria-hidden="true" style={{ background: color }}>{body}</svg>
)
const line = { fill: 'none', stroke: '#fff', strokeWidth: 2, strokeLinecap: 'round', strokeLinejoin: 'round' } as const

const IDEAS: Idea[] = [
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
  { label: 'Eiffel Tower', ask: 'show me the Eiffel Tower', picture: <img src="/ideas/eiffel.jpg" alt="" /> },
  {
    label: 'WhatsApp', ask: 'open WhatsApp',
    picture: icon('#25d366', <g {...line}><path d="M5 19l1.2-3.6A7 7 0 1 1 9 18.4z" /><path d="M10 10c0 2 2 4 4 4" /></g>),
  },
  {
    label: 'Café near me', ask: 'find a café near me',
    picture: icon('#ef4444', <g {...line}><path d="M12 21s-6-5.5-6-10a6 6 0 0 1 12 0c0 4.5-6 10-6 10z" /><circle cx="12" cy="11" r="2" /></g>),
  },
  { label: 'Taj Mahal', ask: 'show me the Taj Mahal', picture: <img src="/ideas/taj.jpg" alt="" /> },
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
  return (
    <ul className={`ideas ${open ? 'open' : ''}`} aria-label="Things to ask A1" inert={!open}>
      {IDEAS.map((idea, i) => {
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
