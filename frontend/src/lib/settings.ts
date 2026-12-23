// Choices kept on this computer: the look and A1's voice.

export type Theme = 'dark' | 'light' | 'system'

const THEME = 'a1.theme'
const RATE = 'a1.voice-rate'
const VOICE = 'a1.voice-name'

export const getTheme = (): Theme => (localStorage.getItem(THEME) as Theme | null) ?? 'dark'

/** The stylesheet sets the colours for each theme (see `data-theme` in index.css). */
export function applyTheme(theme: Theme = getTheme()) {
  document.documentElement.dataset.theme = theme
}

export function setTheme(theme: Theme) {
  localStorage.setItem(THEME, theme)
  applyTheme(theme)
}

/** How fast A1 speaks: 1 is the normal speed. */
export const getVoiceRate = () => {
  const rate = Number(localStorage.getItem(RATE))
  return rate >= 0.6 && rate <= 1.8 ? rate : 1.1
}
export const setVoiceRate = (rate: number) => localStorage.setItem(RATE, String(rate))

/** The name of the computer voice A1 uses, or '' for the usual one. */
export const getVoiceName = () => localStorage.getItem(VOICE) ?? ''
export const setVoiceName = (name: string) =>
  name ? localStorage.setItem(VOICE, name) : localStorage.removeItem(VOICE)
