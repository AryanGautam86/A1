// Reads replies aloud with the voices built into the computer.
// Text arrives in pieces, so each sentence is spoken as soon as it is complete.

import { getVoiceName, getVoiceRate } from '../../lib/settings'
import { tidyNumbers } from '../../lib/text'

let pending = ''
// The first words of a reply may be said at a comma, so that A1 starts talking sooner.
let started = false
const FIRST_WORDS = 8
let onTalk: ((text: string | null) => void) | null = null
let whenQuiet: (() => void)[] = []

function quiet() {
  if (speechSynthesis.speaking || speechSynthesis.pending) return
  if (!pending) started = false
  onTalk?.(null)
  const waiting = whenQuiet
  whenQuiet = []
  waiting.forEach((callback) => callback())
}

function say(text: string) {
  const clean = tidyNumbers(text).replace(/[*_`#|]/g, '').replace(/\s?\[\d+\]/g, '').replace(/https?:\/\/\S+/g, 'link').trim()
  if (!clean) return
  const speech = new SpeechSynthesisUtterance(clean)
  speech.rate = getVoiceRate() // chosen in Settings, a little faster than normal at first
  if (/[\u0900-\u097F]/.test(clean)) speech.lang = 'hi-IN'
  else {
    const chosen = getVoiceName() && speechSynthesis.getVoices().find((voice) => voice.name === getVoiceName())
    if (chosen) speech.voice = chosen
  }
  speech.onstart = () => onTalk?.(clean)
  // The browser needs a moment before it reports that nothing is left.
  speech.onend = speech.onerror = () => setTimeout(quiet, 50)
  speechSynthesis.speak(speech)
}

export const speaker = {
  /** Reports each sentence when it starts, and null when A1 becomes quiet. */
  listen(callback: ((text: string | null) => void) | null) {
    onTalk = callback
  },
  add(text: string) {
    pending += text
    let end = Math.max(...['. ', '? ', '! ', '। ', '\n'].map((mark) => pending.lastIndexOf(mark)))
    if (end < 0 && !started) {
      const comma = pending.indexOf(', ')
      if (comma >= 0 && pending.slice(0, comma).trim().split(/\s+/).length >= FIRST_WORDS) end = comma
    }
    if (end >= 0) {
      started = true
      say(pending.slice(0, end + 1))
      pending = pending.slice(end + 1)
    }
  },
  /** Runs once, when everything said so far has been spoken. */
  afterwards(callback: () => void) {
    whenQuiet.push(callback)
    setTimeout(quiet, 50) // in case nothing is being said
  },
  finish() {
    say(pending)
    pending = ''
    started = false
  },
  /** Waits in the middle of a sentence, because the user may be speaking. */
  hold() {
    speechSynthesis.pause()
  },
  goOn() {
    speechSynthesis.resume()
  },
  stop() {
    pending = ''
    started = false
    whenQuiet = []
    speechSynthesis.cancel()
    speechSynthesis.resume()
    onTalk?.(null)
  },
}
