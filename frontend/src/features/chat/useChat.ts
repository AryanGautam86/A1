import { useCallback, useEffect, useRef, useState } from 'react'
import { getConversation, getHealth, type Artifact, type ChatItem, type ToolCard } from '../../lib/api'
import { askWikipedia } from '../../lib/wikipedia'
import { control, type Command } from '../player/player'
import { speaker } from '../voice/speaker'

type ServerEvent = { turn?: number } & (
  | { type: 'conversation'; id: string }
  | { type: 'delta'; text: string }
  | { type: 'redacted'; text: string }
  | { type: 'replace'; text: string }
  | { type: 'tool'; card: ToolCard }
  | { type: 'artifact'; artifact: Artifact }
  | { type: 'location_request'; request_id: string }
  | { type: 'wikipedia_request'; request_id: string; params: Record<string, string> }
  | { type: 'open_request'; request_id: string; url: string }
  | { type: 'player_request'; request_id: string; command: Command }
  | { type: 'done' }
  | { type: 'error'; message: string }
)

/** What voice mode shows for one question. */
type Shown = { id: number; question: string; cards: Artifact[] }

/** After A1 was started again with a new version, this old page would not understand it. */
async function reloadIfUpdated() {
  const mine = document.querySelector<HTMLScriptElement>('script[src*="/assets/"]')?.getAttribute('src')
  if (!mine) return // the development server
  try {
    const page = await (await fetch('/', { cache: 'no-store' })).text()
    if (!page.includes(mine)) location.reload()
  } catch {
    // A1 is not reachable yet. The next connection checks again.
  }
}

function upsert(items: ChatItem[], card: ToolCard): ChatItem[] {
  const exists = items.some((item) => item.kind === 'tool' && item.id === card.id)
  return exists
    ? items.map((item) => (item.kind === 'tool' && item.id === card.id ? card : item))
    : [...items, card]
}

type Options = {
  muted: boolean
  /** Voice mode has its own new conversation, which never shows up in the chat. */
  voiceMode: boolean
  startPrivate?: boolean
  onActivity: () => void
  /** The first message has started a new chat. */
  onStarted?: (id: string) => void
  /** Agentic RAG chats only: where the agent searches ('files', 'web' or 'file:<name>'). */
  rag?: string
}

export function useChat({ muted, voiceMode, startPrivate = false, onActivity, onStarted, rag }: Options) {
  const ragRef = useRef(rag)
  useEffect(() => {
    ragRef.current = rag
  }, [rag])
  const [items, setItems] = useState<ChatItem[]>([])
  const [result, setResult] = useState<Shown | null>(null)
  // The new question. The old result stays until there is something new to show.
  const asked = useRef<string | null>(null)
  const [isPrivate, setIsPrivate] = useState(startPrivate)
  const [working, setWorking] = useState(false)
  const [connected, setConnected] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const socket = useRef<WebSocket | null>(null)
  const [conversationId, setConversationId] = useState<string | null>(null)
  const conversation = useRef<string | null>(null)
  const active = useRef(false)
  const turn = useRef(0)
  const mutedRef = useRef(muted)
  const startedRef = useRef(onStarted)

  useEffect(() => {
    startedRef.current = onStarted
  }, [onStarted])

  useEffect(() => {
    mutedRef.current = muted
    if (muted) speaker.stop()
  }, [muted])

  const load = useCallback((id: string) => {
    getConversation(id)
      .then((saved) => {
        // Another chat may have been opened in the meantime.
        if (conversation.current !== id) return
        if (saved.length) setItems((current) => (current.length ? current : saved))
        else {
          conversation.current = null
          setConversationId(null)
          setNotice('This chat no longer exists. You can start a new one here.')
        }
      })
      .catch(() => {
        if (conversation.current === id) setError('Could not load this chat.')
      })
  }, [])

  useEffect(() => {
    let closed = false
    let retry: ReturnType<typeof setTimeout>
    let wasLost = false

    function finish() {
      active.current = false
      setWorking(false)
    }

    function startResult() {
      if (asked.current === null) return
      setResult({ id: turn.current, question: asked.current, cards: [] })
      asked.current = null
    }

    function handle(event: ServerEvent) {
      if (event.type === 'tool') {
        // An action that had already started still reports its result after Stop.
        if (event.card.conversation_id !== conversation.current) return
        setItems((list) => upsert(list, event.card))
        onActivity()
        if (event.card.status === 'pending' && !mutedRef.current) {
          speaker.finish()
          speaker.add(
            // Without A1's name, so that it cannot answer itself.
            event.card.risk >= 3 || !voiceMode
              ? 'This needs your approval on the screen.\n'
              : 'Shall I do this? Say my name, then yes or no.\n',
          )
        }
        return
      }
      if (event.type === 'artifact') {
        if (event.artifact.conversation_id !== conversation.current) return
        if (!voiceMode) setItems((list) => [...list, event.artifact])
        else {
          startResult()
          setResult((now) => now && { ...now, cards: [...now.cards, event.artifact] })
        }
        return
      }
      // Ignore anything left over from a reply that was stopped or replaced.
      if (event.turn !== undefined && event.turn !== turn.current) return
      switch (event.type) {
        case 'conversation':
          conversation.current = event.id
          setConversationId(event.id)
          startedRef.current?.(event.id)
          break
        case 'location_request': {
          // The browser asks the user for permission the first time.
          const answer = (position?: GeolocationPosition) =>
            socket.current?.send(
              JSON.stringify({
                type: 'location',
                request_id: event.request_id,
                latitude: position?.coords.latitude ?? null,
                longitude: position?.coords.longitude ?? null,
              }),
            )
          navigator.geolocation.getCurrentPosition(answer, () => answer(), {
            timeout: 15_000,
            maximumAge: 60_000,
          })
          break
        }
        case 'wikipedia_request':
          askWikipedia(event.params).then((data) =>
            socket.current?.send(JSON.stringify({ type: 'wikipedia', request_id: event.request_id, data })),
          )
          break
        case 'open_request': {
          let ok = false
          if (/^https?:\/\//i.test(event.url)) {
            // Without a click, the browser may block this. Then a button does it.
            const tab = window.open(event.url, '_blank')
            if (tab) tab.opener = null
            ok = tab !== null
            if (!ok) {
              const card: Artifact = {
                kind: 'artifact', id: event.request_id, conversation_id: conversation.current ?? '',
                type: 'link', title: 'Open the website', data: { url: event.url },
              }
              if (!voiceMode) setItems((list) => [...list, card])
              else {
                startResult()
                setResult((now) => now && { ...now, cards: [...now.cards, card] })
              }
            }
          }
          socket.current?.send(JSON.stringify({ type: 'opened', request_id: event.request_id, ok }))
          break
        }
        case 'player_request':
          control(event.command).then((answer) =>
            socket.current?.send(JSON.stringify({ type: 'player', request_id: event.request_id, ...answer })),
          )
          break
        case 'redacted':
          setItems((list) => {
            const index = list.findLastIndex((i) => i.kind === 'message' && i.role === 'user')
            return list.map((item, i) =>
              i === index && item.kind === 'message' ? { ...item, text: event.text } : item,
            )
          })
          setNotice('I hid something that looked like a password, key or card number.')
          break
        case 'replace':
          setItems((list) => {
            const index = list.findLastIndex((i) => i.kind === 'message' && i.role === 'assistant')
            // An empty text means that this attempt failed and a new one follows.
            return list.flatMap((item, i) =>
              i !== index || item.kind !== 'message' ? [item] : event.text ? [{ ...item, text: event.text }] : [],
            )
          })
          if (!event.text) speaker.stop()
          break
        case 'delta':
          if (voiceMode) startResult()
          setItems((list) => {
            const last = list.at(-1)
            return last?.kind === 'message' && last.role === 'assistant'
              ? [...list.slice(0, -1), { ...last, text: last.text + event.text }]
              : [...list, { kind: 'message', role: 'assistant', text: event.text }]
          })
          if (!mutedRef.current) speaker.add(event.text)
          break
        case 'done':
          if (!mutedRef.current) speaker.finish()
          finish()
          break
        case 'error':
          speaker.stop()
          setError(event.message)
          finish()
      }
    }

    function connect() {
      const scheme = location.protocol === 'https:' ? 'wss' : 'ws'
      const ws = new WebSocket(`${scheme}://${location.host}/api/chat`)
      socket.current = ws
      ws.onopen = () => {
        setConnected(true)
        if (wasLost) void reloadIfUpdated()
        wasLost = false
      }
      ws.onmessage = (message) => handle(JSON.parse(message.data))
      ws.onclose = () => {
        if (closed) return
        wasLost = true
        setConnected(false)
        // Finds out whether the login ended. A backend that is off is tried again below.
        getHealth().catch(() => {})
        if (active.current) {
          setError('The connection was lost during the reply.')
          finish()
        }
        retry = setTimeout(connect, 2000)
      }
    }

    connect()
    return () => {
      closed = true
      clearTimeout(retry)
      socket.current?.close()
      speaker.stop()
    }
  }, [onActivity, voiceMode])

  const stop = useCallback(() => {
    speaker.stop()
    // Always sent, because laptop control may be waiting for an approval.
    if (socket.current?.readyState === WebSocket.OPEN) {
      socket.current.send(JSON.stringify({ type: 'stop' }))
    }
    if (!active.current) return
    active.current = false
    turn.current += 1
    setWorking(false)
  }, [])

  const request = useCallback((body: object) => {
    if (socket.current?.readyState !== WebSocket.OPEN) {
      setError('A1 is not running. Double-click Start A1 in the A1 folder.')
      return false
    }
    speaker.stop()
    setError(null)
    setNotice(null)
    active.current = true
    turn.current += 1
    setWorking(true)
    socket.current.send(JSON.stringify({ ...body, turn: turn.current }))
    return true
  }, [])

  const send = useCallback(
    (text: string, channel: 'text' | 'voice') => {
      const sent = request({
        type: 'message',
        text,
        channel,
        conversation_id: conversation.current,
        private: isPrivate,
        ...(ragRef.current ? { rag: ragRef.current } : {}),
      })
      if (sent) setItems((list) => [...list, { kind: 'message', role: 'user', text }])
      if (sent && voiceMode) asked.current = text
      return sent
    },
    [request, isPrivate, voiceMode],
  )

  const decide = useCallback(
    (card: ToolCard, decision: 'approve' | 'reject' | 'edit', input?: Record<string, string>) =>
      request({ type: 'decision', approval_id: card.approval_id, decision, input }),
    [request],
  )

  const newChat = useCallback((asPrivate: boolean) => {
    stop()
    setIsPrivate(asPrivate)
    conversation.current = null
    setConversationId(null)
    setItems([])
    setError(null)
    setNotice(null)
  }, [stop])

  const openChat = useCallback((id: string) => {
    if (id === conversation.current) return
    newChat(false)
    conversation.current = id
    setConversationId(id)
    load(id)
  }, [newChat, load])

  const closeResult = useCallback(() => setResult(null), [])

  return { result, closeResult, isPrivate, conversationId, openChat, items, working, connected, error, setError, notice, setNotice, send, decide, stop, newChat }
}
