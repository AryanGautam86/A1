import { useCallback, useEffect, useRef, useState } from 'react'
import { microphoneProblem } from './microphone'
import { speaker } from './speaker'

export type HandsFreeState = 'starting' | 'waiting' | 'listening' | 'understanding'

type ServerEvent =
  | { type: 'ready' | 'sleep' | 'understanding' }
  | { type: 'wake'; again?: boolean }
  | { type: 'command'; text: string }
  | { type: 'error'; message: string; stop?: boolean }

// A sentence of A1 that has its own name in it must not wake A1.
const OWN_NAME = /\ba[\s-]?(1|one)\b/i

function beep(audio: AudioContext) {
  const sound = audio.createOscillator()
  const volume = audio.createGain()
  const now = audio.currentTime
  sound.frequency.setValueAtTime(660, now)
  sound.frequency.setValueAtTime(880, now + 0.08)
  volume.gain.setValueAtTime(0.12, now)
  volume.gain.exponentialRampToValueAtTime(0.001, now + 0.2)
  sound.connect(volume).connect(audio.destination)
  sound.start(now)
  sound.stop(now + 0.2)
}

/** Listens while `on` is true. The sound goes only to the backend on this computer. */
export function useHandsFree(
  on: boolean,
  onCommand: (text: string) => void,
  onError: (message: string, leave: boolean) => void,
) {
  const [state, setState] = useState<HandsFreeState>('starting')
  const [talking, setTalking] = useState(false)
  const [level, setLevel] = useState(0)
  const socket = useRef<WebSocket | null>(null)
  const audio = useRef<AudioContext | null>(null)

  const tell = useCallback((message: object) => {
    if (socket.current?.readyState === WebSocket.OPEN) socket.current.send(JSON.stringify(message))
  }, [])

  useEffect(() => {
    if (!on) return
    let closed = false
    let deaf = false
    let retry: ReturnType<typeof setTimeout>
    let hear: ReturnType<typeof setTimeout>
    let stream: MediaStream | null = null
    let screen: WakeLockSentinel | null = null

    speaker.listen((text) => {
      setTalking(text !== null)
      tell({ type: 'talking', on: text !== null })
      clearTimeout(hear)
      if (text !== null && OWN_NAME.test(text)) {
        deaf = true
        tell({ type: 'forget' })
      } else if (deaf) {
        hear = setTimeout(() => { deaf = false }, 300)
      }
    })

    function handle(event: ServerEvent) {
      switch (event.type) {
        case 'ready':
          setState('waiting')
          break
        case 'wake':
          speaker.hold()
          if (audio.current) beep(audio.current)
          setState('listening')
          break
        case 'understanding':
          setState('understanding')
          break
        case 'sleep':
          speaker.goOn()
          setState('waiting')
          break
        case 'command':
          setState('waiting')
          onCommand(event.text)
          break
        case 'error':
          speaker.goOn()
          setState('waiting')
          onError(event.message, event.stop === true)
      }
    }

    function connect() {
      const scheme = location.protocol === 'https:' ? 'wss' : 'ws'
      const ws = new WebSocket(`${scheme}://${location.host}/api/voice/listen`)
      socket.current = ws
      ws.onmessage = (message) => handle(JSON.parse(message.data))
      ws.onclose = () => {
        if (closed) return
        setState('starting')
        speaker.goOn()
        retry = setTimeout(connect, 2000)
      }
    }

    async function start() {
      const context = new AudioContext({ sampleRate: 16_000 })
      audio.current = context
      try {
        const [microphone] = await Promise.all([
          navigator.mediaDevices.getUserMedia({
            audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
          }),
          context.audioWorklet.addModule('/mic.js'),
        ])
        stream = microphone
      } catch (error) {
        if (!closed) onError(microphoneProblem(error), true)
        return
      }
      if (closed) {
        stream.getTracks().forEach((track) => track.stop())
        return
      }
      const mic = new AudioWorkletNode(context, 'mic', { numberOfOutputs: 0, channelCount: 1, channelCountMode: 'explicit' })
      mic.port.onmessage = ({ data }: MessageEvent<Int16Array<ArrayBuffer>>) => {
        let sum = 0
        for (const sample of data) sum += sample * sample
        setLevel(Math.min(1, Math.sqrt(sum / data.length) / 4000))
        if (!deaf && socket.current?.readyState === WebSocket.OPEN) socket.current.send(data)
      }
      context.createMediaStreamSource(stream).connect(mic)
      connect()
    }

    // Keeps the screen on. It is only a comfort, so a refusal does not matter.
    navigator.wakeLock?.request('screen').then(
      (lock) => (closed ? void lock.release() : (screen = lock)),
      () => {},
    )
    void start()

    return () => {
      closed = true
      clearTimeout(retry)
      clearTimeout(hear)
      speaker.listen(null)
      speaker.goOn()
      socket.current?.close()
      stream?.getTracks().forEach((track) => track.stop())
      void audio.current?.close()
      void screen?.release()
      setState('starting')
      setTalking(false)
      setLevel(0)
    }
  }, [on, onCommand, onError, tell])

  /** After a question from A1, the answer needs no name. */
  const expectAnswer = useCallback(() => {
    tell({ type: 'answer' })
    if (audio.current) beep(audio.current)
    setState('listening')
  }, [tell])

  return { state, talking, level, expectAnswer }
}
