// "Open apps mode", "switch to normal mode", "go to the home page": another mode, without the AI.
const MODE = /\b(normal|chat|typing|apps?|app's|apps'|application|applications|home|main|start)\s*(?:mode|page|screen)\b/i
const MODE_WORD = /\b(open|switch|go|change|move|take|show|start|back|launch|enter|turn)\b/i

/** The mode the user asked for, or null. */
export function modeAsked(text: string): 'normal' | 'apps' | 'home' | null {
  const found = MODE.exec(text)
  if (!found || (!MODE_WORD.test(text) && text.trim().split(/\s+/).length > 3)) return null
  const word = found[1].toLowerCase()
  if (/^(normal|chat|typing)$/.test(word)) return 'normal'
  if (/^(home|main|start)$/.test(word)) return 'home'
  return 'apps'
}
