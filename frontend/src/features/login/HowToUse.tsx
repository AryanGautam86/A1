import { useEffect, useRef, useState, type ReactNode } from 'react'

type Mode = 'voice' | 'normal'

type Section = { title: string; points: ReactNode[] }

const VOICE: Section[] = [
  {
    title: 'Start',
    points: [
      <>Choose <b>Voice mode</b> and allow the microphone once.</>,
      <>Say <b>“A1”</b>, wait for the short beep, then ask. For example: “A1, what is the latest news about ISRO?”</>,
      <>A1 says the answer and shows the result. Say <b>“close”</b> to hide the result.</>,
      <>Say <b>“A1, stop”</b> or press <b>Stop</b> to interrupt.</>,
      <>Point at the A1 logo, or tap it, for 10 ideas to try.</>,
      <>Say <b>“A1, that was wrong”</b> or <b>“A1, that was good”</b> about an answer, or <b>“A1, feedback”</b> and then what you want to tell us.</>,
    ],
  },
  {
    title: 'On this computer',
    points: [
      <>“A1, open YouTube” · “open Calculator” · “open Settings” · “open Downloads”</>,
      <>“A1, play Kesariya” · “pause” · “next song” · “volume up” · “brightness down”</>,
      <>“A1, set a timer for 10 minutes” · “how much time is left?” · “cancel the timer”</>,
      <>“A1, how much battery is left?” · “write a note in Notepad: buy milk”</>,
      <>After opening a site, say “search …” to search on that site.</>,
    ],
  },
  {
    title: 'WhatsApp',
    points: [
      <>“A1, send hello to Riya College on WhatsApp”: A1 types it in WhatsApp, reads it out, then say <b>“approve”</b> to send or <b>“reject”</b>.</>,
      <>“A1, call Rahul” or “A1, call +91 98765 43210” starts the WhatsApp call at once. “A1, end the call” hangs up.</>,
      <>Say names as they are saved in WhatsApp.</>,
    ],
  },
  {
    title: 'Ask and find',
    points: [
      <>News and facts: “A1, latest news about ISRO” (with sources).</>,
      <>Places: “A1, show me the Eiffel Tower” · “find a café near me”.</>,
      <>Memory: “A1, remember that I like mango tea”.</>,
    ],
  },
  {
    title: 'Safety',
    points: [
      <>A1 asks before it sends, deletes or changes anything. For small things say <b>“A1, yes”</b> or <b>“A1, no”</b>.</>,
      <>Messages need “approve”; emails and other big actions need a click on <b>Approve</b>.</>,
      <>English and Hindi both work. Speak clearly; a quiet room helps.</>,
    ],
  },
]

const NORMAL: Section[] = [
  {
    title: 'Chat',
    points: [
      <>Type and press <b>Enter</b> to send. <b>Shift + Enter</b> starts a new line.</>,
      <>Press the <b>microphone</b> to speak instead of typing. The round button opens Voice mode.</>,
      <>The idea chips under the box fill it in for you, to edit or send.</>,
      <><b>Recents</b> lists your chats. The <b>…</b> menu renames or deletes one; the search icon finds a chat.</>,
    ],
  },
  {
    title: 'Files and Agentic RAG',
    points: [
      <>Add a PDF, CSV or Excel file with <b>+</b> in the box or on the <b>Files</b> page, then ask about it: totals, charts, what a page says.</>,
      <><b>Agentic RAG</b> has its own chats: an agent searches your files, or the web, step by step and gives the source of each fact.</>,
    ],
  },
  {
    title: 'Memory and privacy',
    points: [
      <>A1 remembers useful facts about you. See or change them under <b>Memory</b>.</>,
      <>The <b>glasses</b> button at the top right starts a private chat: nothing from it is remembered.</>,
    ],
  },
  {
    title: 'Approvals',
    points: [
      <>Before A1 sends, deletes or changes anything, a card appears: <b>Approve</b>, <b>Reject</b> or <b>Edit</b>.</>,
      <>Laptop actions, WhatsApp, email and calendar all work the same way as in Voice mode.</>,
    ],
  },
  {
    title: 'Settings',
    points: [
      <>Click your name at the bottom left: <b>Settings</b> (theme, voice speed, delete chats), <b>Personalization</b>, <b>Connections</b> (Gmail, Calendar, Drive), <b>Help</b> and <b>Log out</b>.</>,
    ],
  },
]

/** “How to use”: a panel under its button. Pick a mode, then see its important instructions. */
export default function HowToUse({ onClose }: { onClose: () => void }) {
  const panel = useRef<HTMLDivElement>(null)
  const [mode, setMode] = useState<Mode | null>(null)
  useEffect(() => {
    panel.current?.focus()
    const escape = (event: KeyboardEvent) => event.key === 'Escape' && onClose()
    addEventListener('keydown', escape)
    return () => removeEventListener('keydown', escape)
  }, [onClose])

  return (
    <div ref={panel} id="how-to" className="how-to" role="region" aria-label="How to use A1" tabIndex={-1}>
      <header>
        <h2>How to use A1</h2>
        <button type="button" className="close" aria-label="Close" onClick={onClose}>✕</button>
      </header>
      <div className="how-tabs" role="tablist" aria-label="Choose a mode">
        {(['voice', 'normal'] as const).map((tab) => (
          <button
            key={tab} type="button" role="tab" aria-selected={mode === tab}
            className={tab === 'voice' ? 'voice-choice' : 'normal-choice'} onClick={() => setMode(tab)}
            data-track={`how-to:${tab}`}
          >
            {tab === 'voice' ? 'Voice mode' : 'Normal mode'}
          </button>
        ))}
      </div>
      {mode === null ? (
        <p className="how-pick">Choose a mode above to see how to use it.</p>
      ) : (
        <div className="how-body" role="tabpanel">
          {(mode === 'voice' ? VOICE : NORMAL).map((section) => (
            <section key={section.title}>
              <h3>{section.title}</h3>
              <ul>{section.points.map((point, i) => <li key={i}>{point}</li>)}</ul>
            </section>
          ))}
        </div>
      )}
    </div>
  )
}
