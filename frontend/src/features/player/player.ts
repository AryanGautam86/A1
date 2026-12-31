/**
 * A YouTube player inside A1's own page, for devices without laptop control (a phone, or
 * another computer). A1 can control it by voice, which it cannot do with a YouTube tab.
 * It lives outside React, so it keeps playing when the user changes mode.
 */

type Video = { id: string; title: string }
export type Command =
  | { do: 'play'; videos: Video[] }
  | { do: 'media'; key: string }
  | { do: 'page'; action: string }
  | { do: 'volume'; level?: number | null; change?: number | null; mute?: boolean | null }
export type Answer = { ok: boolean; text: string }

// The few parts of the YouTube IFrame API that A1 uses.
type YTPlayer = {
  loadVideoById(id: string): void
  playVideo(): void
  pauseVideo(): void
  stopVideo(): void
  getPlayerState(): number
  getCurrentTime(): number
  seekTo(seconds: number, allowSeekAhead: boolean): void
  getVolume(): number
  setVolume(volume: number): void
  mute(): void
  unMute(): void
  isMuted(): boolean
  getPlaybackRate(): number
  setPlaybackRate(rate: number): void
  getIframe(): HTMLIFrameElement
  getVideoUrl(): string
}
type YTNamespace = {
  Player: new (element: HTMLElement, options: object) => YTPlayer
}
declare global {
  interface Window {
    YT?: YTNamespace
    onYouTubeIframeAPIReady?: () => void
  }
}

const PLAYING = 1
const BUFFERING = 3
const RATES = [0.5, 0.75, 1, 1.25, 1.5, 2]

let api: Promise<YTNamespace> | null = null
let box: HTMLDivElement | null = null
let label: HTMLSpanElement | null = null
let player: YTPlayer | null = null
let ready: Promise<YTPlayer> | null = null
let current: Video | null = null
let trying = '' // the video a play is waiting for
// Each play waits for the first of: playing, refused (an error), or time up.
let settle: ((what: 'playing' | 'refused') => void) | null = null
// Phones let a page start sound only after the user has touched it once. Voice mode listens
// without a tap, so the first video may start without sound, and the next touch turns it on.
let silenced = false
let soundButton: HTMLButtonElement | null = null

const mayPlaySound = () => navigator.userActivation?.hasBeenActive ?? true

function soundOn() {
  if (!silenced || !player) return
  silenced = false
  player.unMute()
  player.playVideo()
  soundButton?.classList.remove('open')
}

function silence(made: YTPlayer) {
  silenced = true
  made.mute()
  soundButton?.classList.add('open')
  // Any touch on A1 counts, not only on the video.
  document.addEventListener('pointerdown', soundOn, { once: true, capture: true })
}

function loadApi(): Promise<YTNamespace> {
  api ??= new Promise((resolve, reject) => {
    if (window.YT?.Player) return resolve(window.YT)
    const before = window.onYouTubeIframeAPIReady
    window.onYouTubeIframeAPIReady = () => {
      before?.()
      if (window.YT) resolve(window.YT)
    }
    const script = document.createElement('script')
    script.src = 'https://www.youtube.com/iframe_api'
    script.onerror = () => {
      api = null
      reject(new Error('YouTube could not be reached.'))
    }
    document.head.append(script)
  })
  return api
}

// A song asked for while A1's tab was behind another tab, such as YouTube that A1 opened. A phone
// never starts a video in a hidden tab, so it starts when the user comes back to A1.
let later: Video[] | null = null
const hidden = () => document.visibilityState === 'hidden'

const behind = (title = 'The song') => ({
  ok: false,
  text: `${title} is ready. A1's tab is behind another tab: go back to the A1 tab and it starts there.`,
})

document.addEventListener('visibilitychange', () => {
  if (document.visibilityState !== 'visible' || !later) return
  const videos = later
  later = null
  void play(videos)
})

function close() {
  later = null
  player?.stopVideo()
  current = null
  box?.classList.remove('open')
}

function makeBox(): HTMLDivElement {
  const element = document.createElement('div')
  element.className = 'a1-player'
  element.setAttribute('role', 'region')
  element.setAttribute('aria-label', 'Video')
  const bar = document.createElement('div')
  bar.className = 'a1-player-bar'
  label = document.createElement('span')
  const shut = document.createElement('button')
  shut.type = 'button'
  shut.textContent = '×'
  shut.title = 'Close the video'
  shut.setAttribute('aria-label', 'Close the video')
  shut.onclick = close
  bar.append(label, shut)
  soundButton = document.createElement('button')
  soundButton.type = 'button'
  soundButton.className = 'a1-player-sound'
  soundButton.textContent = 'Tap for sound'
  soundButton.onclick = soundOn
  const screen = document.createElement('div')
  element.append(bar, soundButton, screen)
  document.body.append(element)
  return element
}

async function getPlayer(first: string): Promise<YTPlayer> {
  if (ready) return ready
  ready = loadApi().then((YT) => {
    box ??= makeBox()
    box.classList.add('open') // a hidden player may never get ready
    const screen = box.lastElementChild as HTMLElement
    return new Promise<YTPlayer>((resolve) => {
      const made: YTPlayer = new YT.Player(screen, {
        videoId: first,
        width: '100%',
        height: '100%',
        // Without sound, a phone lets it start by itself.
        playerVars: { autoplay: 1, playsinline: 1, rel: 0, mute: mayPlaySound() ? 0 : 1 },
        events: {
          onReady: () => resolve(made),
          onStateChange: (event: { data: number }) => {
            if (event.data === PLAYING) settle?.('playing')
          },
          // 101 and 150: the owner does not allow it outside YouTube. 100: removed. 2, 5: bad ID.
          // YouTube may report the same refusal twice: only the video being tried counts.
          onError: () => {
            if (!trying || made.getVideoUrl().includes(trying)) settle?.('refused')
          },
        },
      })
    })
  })
  ready.catch(() => {
    ready = null
  })
  return ready
}

function waitFor(seconds: number): Promise<'playing' | 'refused' | 'waiting'> {
  return new Promise((resolve) => {
    const timer = setTimeout(() => {
      settle = null
      resolve('waiting')
    }, seconds * 1000)
    settle = (what) => {
      clearTimeout(timer)
      settle = null
      resolve(what)
    }
  })
}

async function play(videos: Video[]): Promise<Answer> {
  later = null
  if (hidden()) {
    later = videos
    return behind(videos[0]?.title)
  }
  const end = Date.now() + 16_000 // A1 waits 20 seconds for the answer
  for (const video of videos.slice(0, 5)) {
    const left = (end - Date.now()) / 1000
    if (left < 2) break
    let made: YTPlayer
    trying = video.id
    const outcome = waitFor(Math.min(left, ready ? 6 : 10))
    try {
      const fresh = !ready
      made = await Promise.race([
        getPlayer(video.id),
        new Promise<never>((_, reject) => setTimeout(() => reject(new Error('YouTube did not load.')), left * 1000)),
      ])
      if (!mayPlaySound()) silence(made)
      else if (silenced) soundOn()
      if (!fresh) made.loadVideoById(video.id)
    } catch {
      settle = null
      return { ok: false, text: '' }
    }
    player = made
    current = video
    if (label) label.textContent = video.title
    box?.classList.add('open')
    const what = await outcome
    if (what === 'refused') continue
    const state = made.getPlayerState()
    if (what === 'waiting' && state !== PLAYING && state !== BUFFERING && hidden()) {
      // The user went to another tab while it loaded.
      later = videos.slice(videos.indexOf(video))
      return behind(video.title)
    }
    if (what === 'waiting' && state !== PLAYING && state !== BUFFERING) {
      // The browser did not let it start by itself.
      return { ok: false, text: `${video.title} is on the screen. Tap play to start it.` }
    }
    if (silenced) {
      return { ok: false, text: `${video.title} is playing without sound. Tap the screen once for sound.` }
    }
    return { ok: true, text: video.title }
  }
  close()
  return { ok: false, text: '' }
}

function media(key: string): Answer {
  if (!player || !current) return { ok: false, text: 'No video is playing in A1.' }
  const state = player.getPlayerState()
  switch (key) {
    case 'pause':
    case 'stop':
      player.pauseVideo()
      return { ok: true, text: 'Paused.' }
    case 'play':
      player.playVideo()
      return { ok: true, text: state === PLAYING ? 'It is playing.' : 'Playing.' }
    case 'play_pause':
      if (state === PLAYING) {
        player.pauseVideo()
        return { ok: true, text: 'Paused.' }
      }
      player.playVideo()
      return { ok: true, text: 'Playing.' }
    case 'next':
    case 'previous':
      // The words the server knows: A1 then chooses a similar song, as a radio would.
      return { ok: true, text: 'This player has no next or previous song.' }
  }
  return { ok: false, text: '' }
}

function page(action: string): Answer {
  if (!player || !current) return { ok: false, text: 'No video is playing in A1.' }
  const now = player.getCurrentTime()
  switch (action) {
    case 'skip_forward':
      player.seekTo(now + 10, true)
      return { ok: true, text: 'Forward 10 seconds.' }
    case 'skip_back':
      player.seekTo(Math.max(0, now - 10), true)
      return { ok: true, text: 'Back 10 seconds.' }
    case 'mute':
      if (player.isMuted()) {
        player.unMute()
        return { ok: true, text: 'Sound on.' }
      }
      player.mute()
      return { ok: true, text: 'Muted.' }
    case 'faster':
    case 'slower': {
      const rate = player.getPlaybackRate()
      const index = RATES.findIndex((r) => r >= rate)
      const next = RATES[Math.min(RATES.length - 1, Math.max(0, (index < 0 ? 2 : index) + (action === 'faster' ? 1 : -1)))]
      player.setPlaybackRate(next)
      return { ok: true, text: next === 1 ? 'Normal speed.' : `Speed ${next}.` }
    }
    case 'full_screen':
      // Browsers allow full screen only after a tap, so it may be refused.
      player.getIframe().requestFullscreen?.().catch(() => {})
      return { ok: true, text: 'Full screen.' }
    case 'exit_full_screen':
      if (document.fullscreenElement) document.exitFullscreen().catch(() => {})
      return { ok: true, text: 'Full screen is off.' }
    case 'top':
      player.seekTo(0, true)
      return { ok: true, text: 'From the start.' }
  }
  return { ok: false, text: `The video in A1 cannot ${action.replaceAll('_', ' ')}.` }
}

function volume(command: Extract<Command, { do: 'volume' }>): Answer {
  if (!player || !current) return { ok: false, text: 'No video is playing in A1.' }
  if (command.mute === true) {
    player.mute()
    return { ok: true, text: 'Muted.' }
  }
  if (command.mute === false) player.unMute()
  let level = player.getVolume()
  if (typeof command.level === 'number') level = command.level
  else if (typeof command.change === 'number') level += command.change
  else if (command.mute === false) return { ok: true, text: 'Sound on.' }
  level = Math.round(Math.min(100, Math.max(0, level)))
  player.setVolume(level)
  if (level > 0 && player.isMuted()) player.unMute()
  return { ok: true, text: `Video volume ${level}.` }
}

/** Does what A1 asked, and says what happened. */
export async function control(command: Command): Promise<Answer> {
  try {
    switch (command.do) {
      case 'play':
        return await play(command.videos ?? [])
      case 'media':
        return media(command.key)
      case 'page':
        return page(command.action)
      case 'volume':
        return volume(command)
    }
  } catch {
    // The player is not ready, or YouTube changed something.
  }
  return { ok: false, text: '' }
}
