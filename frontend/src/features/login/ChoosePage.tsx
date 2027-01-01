import { useCallback, useEffect, useRef, useState } from 'react'
import Logo from '../../Logo'
import HowToUse from './HowToUse'
import SendFeedback from '../feedback/SendFeedback'
import AccountCorner from '../account/AccountCorner'
import AskPermission from '../apps/AskPermission'

export type Mode = 'voice' | 'normal' | 'apps' | 'platform'

type Props = { name?: string; onChoose: (mode: Mode) => void; onLogOut: () => Promise<void> }

/** The second page: how do you want to use A1 now? */
export default function ChoosePage({ name, onChoose, onLogOut }: Props) {
  const first = name?.trim().split(/\s+/)[0]
  // The panel opens while the pointer is on “How to use”, or stays open after a click.
  const [sendingFeedback, setSendingFeedback] = useState(false)
  const [pinned, setPinned] = useState(false)
  const [hovered, setHovered] = useState(false)
  const leaving = useRef<ReturnType<typeof setTimeout>>(undefined)
  const help = pinned || hovered
  const closeHelp = useCallback(() => {
    clearTimeout(leaving.current)
    setPinned(false)
    setHovered(false)
  }, [])
  useEffect(() => () => clearTimeout(leaving.current), [])
  return (
    <div className="choose">
      <Logo state="calm" colored />
      <div className="choose-title">
        {first && <p className="hello">Hi, {first}</p>}
        <h1>How do you want to use A1?</h1>
      </div>
      <div className="choices">
        <button type="button" className="voice-choice" data-track="choose:voice" onClick={() => onChoose('voice')}>
          <span className="choice-icon" aria-hidden="true">
            <span className="mini-bars"><i /><i /><i /></span>
          </span>
          <strong>Voice mode</strong>
          <span>Say “A1”, then ask. It says the answer and shows the result.</span>
          <span className="examples" aria-hidden="true">
            <span>“A1, play a song”</span>
            <span>“A1, set a timer”</span>
          </span>
          <span className="go" aria-hidden="true">Start talking →</span>
        </button>
        <button type="button" className="normal-choice" data-track="choose:normal" onClick={() => onChoose('normal')}>
          <span className="choice-icon" aria-hidden="true">
            <svg viewBox="0 0 24 24"><path d="M5 5h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-7l-5 4v-4H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2z" /><path d="M8 10h8M8 13h5" /></svg>
          </span>
          <strong>Normal mode</strong>
          <span>Type or speak, and read the answers.</span>
          <span className="examples" aria-hidden="true">
            <span>Chats and files</span>
            <span>Memory</span>
          </span>
          <span className="go" aria-hidden="true">Open chat →</span>
        </button>
        <button type="button" className="apps-choice" data-track="choose:apps" onClick={() => onChoose('apps')}>
          <span className="choice-icon" aria-hidden="true">
            <span className="app-dots"><i /><i /><i /><i /></span>
          </span>
          <strong>Apps mode</strong>
          <span>All your apps and websites in one place. Click one to open it.</span>
          <span className="examples" aria-hidden="true">
            <span>YouTube</span>
            <span>JioHotstar</span>
            <span>Chrome</span>
          </span>
          <span className="go" aria-hidden="true">Open apps →</span>
        </button>
        <button type="button" className="platform-choice" data-track="choose:platform" onClick={() => onChoose('platform')}>
          <span className="choice-icon" aria-hidden="true">
            <svg viewBox="0 0 24 24"><path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0V4z" /><path d="M17 5h3v2a3 3 0 0 1-3 3M7 5H4v2a3 3 0 0 0 3 3" /></svg>
          </span>
          <strong>Platform mode</strong>
          <span>Coding contests, online assessments, quizzes and more. Take one, or organize your own.</span>
          <span className="examples" aria-hidden="true">
            <span>Coding</span>
            <span>Online assessment</span>
            <span>Quant</span>
          </span>
          <span className="go" aria-hidden="true">Open platform →</span>
        </button>
      </div>
      <p className="switch-hint">You can switch between them any time, also by saying “open apps mode”.</p>
      <AskPermission />
      <AccountCorner onLogOut={onLogOut} />
      <div className="corner-tools">
      <button type="button" className="feedback-button" data-track="choose:send-feedback" onClick={() => setSendingFeedback(true)}>
        Feedback
      </button>
      <div
        className="how-corner"
        onMouseEnter={() => {
          clearTimeout(leaving.current)
          setHovered(true)
        }}
        onMouseLeave={() => {
          leaving.current = setTimeout(() => setHovered(false), 400)
        }}
      >
        <button
          type="button" className="how-button" data-track="choose:how-to-use" aria-expanded={help} aria-controls="how-to"
          onClick={() => (pinned ? closeHelp() : setPinned(true))}
        >
          <span className="how-switch" aria-hidden="true"><span /></span>
          How to use
        </button>
        {help && <HowToUse onClose={closeHelp} />}
      </div>
      </div>
      {sendingFeedback && <SendFeedback onClose={() => setSendingFeedback(false)} />}
    </div>
  )
}
