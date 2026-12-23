import { useCallback, useEffect, useRef, useState } from 'react'
import { transcribe } from '../../lib/api'
import { microphoneProblem } from './microphone'

const MIN_MS = 400
const MAX_MS = 60_000

type State = 'idle' | 'recording' | 'transcribing'

export function useRecorder(onText: (text: string) => void, onError: (message: string) => void) {
  const [state, setState] = useState<State>('idle')
  const recorder = useRef<MediaRecorder | null>(null)
  const wanted = useRef(false)
  const busy = useRef(false)

  const stop = useCallback(() => {
    wanted.current = false
    if (recorder.current?.state === 'recording') recorder.current.stop()
  }, [])

  const start = useCallback(async () => {
    if (busy.current) return
    busy.current = true
    wanted.current = true
    let stream: MediaStream
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    } catch (error) {
      busy.current = false
      onError(microphoneProblem(error))
      return
    }
    const release = () => stream.getTracks().forEach((track) => track.stop())
    if (!wanted.current) {
      // The mic was pressed again while the browser was asking for permission.
      release()
      busy.current = false
      return
    }

    const chunks: Blob[] = []
    const began = Date.now()
    const recording = new MediaRecorder(stream)
    recorder.current = recording
    const limit = setTimeout(stop, MAX_MS)
    recording.ondataavailable = (event) => chunks.push(event.data)
    recording.onstop = async () => {
      clearTimeout(limit)
      release()
      try {
        if (Date.now() - began < MIN_MS) {
          onError('That was too short. Press the mic, speak, then press it again.')
          return
        }
        setState('transcribing')
        const { text } = await transcribe(new Blob(chunks, { type: recording.mimeType }))
        if (text) onText(text)
        else onError('I did not hear anything. Please try again.')
      } catch (error) {
        onError(error instanceof Error ? error.message : 'Speech failed. Please try again.')
      } finally {
        busy.current = false
        setState('idle')
      }
    }
    recording.start()
    setState('recording')
  }, [onText, onError, stop])

  useEffect(() => stop, [stop])

  return { state, start, stop }
}
