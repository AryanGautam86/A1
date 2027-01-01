import { useCallback, useEffect, useRef, useState, type CSSProperties } from 'react'
import Logo from '../../Logo'
import { markActive } from '../../lib/idle'
import AccountCorner from '../account/AccountCorner'
import ToolItem from '../approvals/ToolItem'
import { useChat } from '../chat/useChat'
import Feedback from '../feedback/Feedback'
import SendFeedback from '../feedback/SendFeedback'
import Ideas from './Ideas'
import Result from './Result'
import { speaker } from './speaker'
import { useHandsFree } from './useHandsFree'
import { go } from '../../lib/route'
import { modeAsked } from './modes'

// Said after the name. These work at once, without the AI.
const STOP = /^(please )?(stop|stop it|stop talking|be quiet|quiet|cancel|band karo|ruko|रुको|बंद करो)( please| now)?[.!।]?$/i
// Only while something is shown. Short words are often heard a little wrong: "closed it", "close hit".
const CLOSE = /^\W*(please )?(clos\w*|hide|hides|remove|clear)( [\w']+){0,3}\W*$/i
const NOT_THE_PICTURE = /\b(apps?|windows?|programs?|tabs?|calculator|notepad|laptop|files?)\b/i
const SLOW_MS = 4000
// "A1, feedback: …", "A1, send feedback", "A1, I have a suggestion …". Without words after it, A1 asks.
const FEEDBACK = /^\W*(please )?((i want to |i'd like to |let me )?(send|give|leave|share) (some |a |my )?feedback|feedback|i have (some |a )?(feedback|suggestion|idea)|report (a |this )?(bug|problem))\b[\s,:.-]*(.*?)\W*$/i
// About the answer that is shown: "A1, that was wrong", "A1, good answer".
const BAD = /^\W*((that|this|it)( answer)?( was|'s| is)? (wrong|bad|incorrect|not right|not helpful|useless)|(wrong|bad) answer|thumbs down)\W*$/i
const GOOD = /^\W*((that|this|it)( answer)?( was|'s| is)? (good|great|right|correct|helpful|perfect|nice)|(good|great|right) answer|thumbs up)\W*$/i
// "A1, log out". Not "log out of WhatsApp": that is for the AI.
const LOG_OUT = /^\W*(please )?(log ?out|log me out|sign ?out|sign me out)( of (a1|here|this app|my account))?( please| now)?\W*$/i
const CANCEL = /^\W*(no|nothing|cancel|never ?mind|forget it)\W*$/i

function kindOf(text: string): 'bug' | 'idea' | 'other' {
  if (/\b(bug|problem|error|broken|crash\w*|fail\w*|wrong|stuck|slow)\b|(not|n'?t) work/i.test(text)) return 'bug'
  if (/\b(idea|suggest\w*|please add|could you add|feature|wish|would be nice|should)\b/i.test(text)) return 'idea'
  return 'other'
}

const post = (path: string, body: object) =>
  fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
    .then((response) => response.ok, () => false)

type Props = { isPrivate: boolean; onLeave: () => void; onLogOut: () => Promise<void> }

const nothing = () => {}

/** You speak, and A1 says and shows what it found. Nothing of this goes into the chat. */
export default function VoiceMode({ isPrivate, onLeave, onLogOut }: Props) {
  const chat = useChat({ muted: false, voiceMode: true, startPrivate: isPrivate, onActivity: nothing })
  const { items, working, error, send, stop, setError, result, closeResult } = chat
  const [problem, setProblem] = useState<string | null>(null) // voice mode cannot go on
  const [sendingFeedback, setSendingFeedback] = useState(false)

  // A ref, because a new callback would start the microphone again.
  const isShowing = useRef(false)
  useEffect(() => {
    isShowing.current = result !== null
  }, [result])

  // While A1 speaks or works, "stop" stops A1. Otherwise it is for the music.
  const busy = useRef(false)

  // Set while A1 waits for the words of spoken feedback.
  const takingFeedback = useRef(false)
  const onLeaveRef = useRef(onLeave)
  useEffect(() => {
    onLeaveRef.current = onLeave
  }, [onLeave])
  const onLogOutRef = useRef(onLogOut)
  useEffect(() => {
    onLogOutRef.current = onLogOut
  }, [onLogOut])
  // Opens the microphone for an answer. Set below, because it comes from useHandsFree.
  const expectAnswerRef = useRef<() => void>(nothing)
  const conversation = useRef<string | null>(null)
  useEffect(() => {
    conversation.current = chat.conversationId
  }, [chat.conversationId])

  const sendSpokenFeedback = useCallback((text: string, said = text) => {
    void post('/api/feedback/app', { kind: kindOf(said), message: text.slice(0, 2000), page: 'voice' }).then((ok) =>
      speaker.add(ok ? 'Thank you. I sent your feedback.\n' : 'Sorry, I could not send your feedback. Please try again.\n'),
    )
  }, [])

  const onCommand = useCallback(
    (text: string) => {
      markActive()
      if (takingFeedback.current) {
        takingFeedback.current = false
        if (CANCEL.test(text) || STOP.test(text)) speaker.add('Okay, no feedback.\n')
        else sendSpokenFeedback(text.trim())
        return
      }
      if (LOG_OUT.test(text)) {
        speaker.stop()
        speaker.add('Logging you out. Goodbye.\n')
        // After A1 said it, or soon if it cannot speak.
        let done = false
        const leave = () => {
          if (done) return
          done = true
          void onLogOutRef.current()
        }
        speaker.afterwards(leave)
        setTimeout(leave, 4000)
        return
      }
      const mode = modeAsked(text)
      if (mode) {
        speaker.stop()
        speaker.add(mode === 'normal' ? 'Opening Normal mode.\n' : mode === 'apps' ? 'Opening Apps mode.\n'
          : mode === 'platform' ? 'Opening Platform mode.\n' : 'Going home.\n')
        let done = false
        const leave = () => {
          if (done) return
          done = true
          if (mode === 'normal') onLeaveRef.current()
          else go(mode === 'home' ? '#/home' : `#/${mode}`)
        }
        speaker.afterwards(leave)
        setTimeout(leave, 2500)
        return
      }
      const feedback = FEEDBACK.exec(text)
      if (feedback) {
        speaker.stop()
        const words = feedback.at(-1)?.trim() ?? ''
        if (words.length >= 3) sendSpokenFeedback(words, text)
        else {
          takingFeedback.current = true
          speaker.add('What would you like to tell us?\n')
          speaker.afterwards(() => setTimeout(expectAnswerRef.current, 500))
        }
        return
      }
      const rating = BAD.test(text) ? -1 : GOOD.test(text) ? 1 : 0
      if (rating && isShowing.current && conversation.current) {
        speaker.stop()
        void post('/api/feedback', { conversation_id: conversation.current, from_end: 0, rating }).then((ok) =>
          speaker.add(
            !ok ? 'Sorry, I could not save that.\n'
            : rating === 1 ? 'Thanks, glad it helped.\n'
            : 'Thanks for telling me. Say “A1, feedback” to tell us more.\n',
          ),
        )
        return
      }
      if (STOP.test(text) && busy.current) stop()
      else if (isShowing.current && CLOSE.test(text) && !NOT_THE_PICTURE.test(text)) {
        speaker.stop()
        closeResult()
      } else void send(text, 'voice')
    },
    [send, stop, closeResult, sendSpokenFeedback],
  )
  const onVoiceError = useCallback(
    (message: string, fatal: boolean) => {
      if (fatal) {
        setProblem(message)
        return
      }
      // Cleared first, so that the same problem is also said the second time.
      setError(null)
      setTimeout(() => setError(message))
    },
    [setError],
  )
  const { state, talking, level, expectAnswer } = useHandsFree(problem === null, onCommand, onVoiceError)
  useEffect(() => {
    expectAnswerRef.current = expectAnswer
  }, [expectAnswer])
  useEffect(() => {
    busy.current = talking || working
  }, [talking, working])
  // Listening to A1 is using A1 too.
  useEffect(() => {
    if (talking) markActive()
  }, [talking])

  const last = items.at(-1)
  const answer = last?.kind === 'message' && last.role === 'assistant' ? last.text : ''
  const waiting = items.filter((item) => item.kind === 'tool' && item.status === 'pending')

  useEffect(() => {
    if (error) speaker.add(`${error}\n`)
  }, [error])

  // Nobody should wonder in silence whether A1 is still working.
  const silent = working && !answer
  useEffect(() => {
    if (!silent) return
    const timer = setTimeout(() => speaker.add('One moment.\n'), SLOW_MS)
    return () => clearTimeout(timer)
  }, [silent])

  // Opens the microphone once for each question that A1 finished saying.
  const answered = useRef('')
  const question =
    !working && !talking && state === 'waiting' && waiting.length === 0 && /[?？]\W*$/.test(answer)
  useEffect(() => {
    if (!question || answered.current === answer) return
    // A short wait, so that A1 does not hear the end of its own voice.
    const timer = setTimeout(() => {
      answered.current = answer
      expectAnswer()
    }, 500)
    return () => clearTimeout(timer)
  }, [question, answer, expectAnswer])

  // A typed WhatsApp message: A1 reads it out, then listens for "approve" or "reject".
  const message = waiting.find((item) => item.kind === 'tool' && item.tool === 'send_whatsapp')
  const card = message?.kind === 'tool' ? message : null
  const readOut = useRef('')
  useEffect(() => {
    if (!card || readOut.current === `${card.id} ${card.approval_id}`) return
    readOut.current = `${card.id} ${card.approval_id}`
    const fields = card.preview?.fields ?? []
    const chat = fields.find((f) => f.label === 'Chat')?.value.replace(/ \(you said .*\)$/, '')
    const text = fields.find((f) => f.key === 'text')?.value ?? ''
    speaker.add(`I typed it in WhatsApp for ${chat ?? fields.find((f) => f.key === 'to')?.value ?? ''}: ${text}\nSay approve to send it, or reject.\n`)
    speaker.afterwards(() => setTimeout(expectAnswer, 500))
  }, [card, expectAnswer])

  // The ring of ideas opens when the pointer is on A1, or with a tap. It closes a moment after
  // the pointer leaves, so that it can move from A1 to an idea.
  const [ideas, setIdeas] = useState(false)
  const closing = useRef<ReturnType<typeof setTimeout>>(undefined)
  const openIdeas = useCallback((open: boolean, after = 0) => {
    clearTimeout(closing.current)
    if (open || !after) setIdeas(open)
    else closing.current = setTimeout(() => setIdeas(false), after)
  }, [])
  useEffect(() => {
    if (!ideas) return
    const escape = (event: KeyboardEvent) => event.key === 'Escape' && setIdeas(false)
    addEventListener('keydown', escape)
    return () => removeEventListener('keydown', escape)
  }, [ideas])

  const [look, text] =
    problem ? ['', 'Voice mode cannot start']
    : state === 'starting' ? ['busy', 'Getting ready…']
    : state === 'listening' ? ['hearing', 'Listening…']
    : state === 'understanding' ? ['busy', 'Understanding…']
    : talking ? ['talking', 'Say “A1, stop” to interrupt']
    : waiting.length ? ['calm', 'Waiting for your approval']
    : working ? ['busy', 'Working on it…']
    : ['calm', 'Say “A1”, then ask']
  const idle = text === 'Say “A1”, then ask'

  // An approval is more important than a result.
  const shown = waiting.length === 0 && (answer || result?.cards.length) ? result : null

  return (
    <section
      className={`voice-mode ${shown ? 'showing' : ''}`} aria-label="Voice mode"
      style={{ '--level': level } as CSSProperties}
    >
      <AccountCorner onLogOut={onLogOut} />
      {shown && <Result key={shown.id} question={shown.question} answer={answer} cards={shown.cards} />}
      <div className="voice-core">
        <div
          className={`aura ${look}`}
          onMouseEnter={() => idle && !shown && openIdeas(true)}
          onMouseMove={() => idle && !shown && !ideas && openIdeas(true)}
          onMouseLeave={() => openIdeas(false, 350)}
        >
          <span className="ring" aria-hidden="true" /><span className="ring" aria-hidden="true" /><span className="ring" aria-hidden="true" />
          {idle && !shown ? (
            <button
              type="button" className="logo-button" aria-expanded={ideas} data-track="voice:ideas"
              aria-label="Things to ask A1" onClick={() => openIdeas(!ideas)}
            >
              <Logo state={look} colored />
            </button>
          ) : <Logo state={look} colored />}
          {idle && !shown && (
            <Ideas open={ideas} onAsk={(text) => { openIdeas(false); onCommand(text) }} />
          )}
        </div>
        <p className="voice-state" role="status">{text}</p>
        {idle && !shown && <p className="voice-hint">Point at A1 or tap it for ideas</p>}
        {(problem ?? error) && <p className="error" role="alert">{problem ?? error}</p>}
      </div>
      {waiting.length > 0 && (
        <div className="waiting">
          {waiting.map((card) => card.kind === 'tool' && (
            <ToolItem
              key={`${card.id} ${card.approval_id}`}
              card={card} busy={working} byVoice onDecide={chat.decide}
            />
          ))}
        </div>
      )}
      <div className="voice-actions">
        {shown && !working && chat.conversationId && (
          <Feedback key={shown.id} conversationId={chat.conversationId} fromEnd={0} />
        )}
        {shown && <button type="button" onClick={closeResult}>Close</button>}
        {problem ? (
          <button type="button" className="primary" onClick={() => setProblem(null)}>Try again</button>
        ) : (
          <button type="button" data-track="voice:stop" onClick={stop} disabled={!working && !talking && !waiting.length}>Stop</button>
        )}
        <button type="button" data-track="voice:normal-mode" onClick={onLeave}>Normal mode</button>
        <button type="button" className="feedback-button" data-track="voice:send-feedback" onClick={() => setSendingFeedback(true)}>
          Feedback
        </button>
      </div>
      {sendingFeedback && <SendFeedback onClose={() => setSendingFeedback(false)} />}
    </section>
  )
}
