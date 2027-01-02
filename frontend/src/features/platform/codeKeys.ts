import type { KeyboardEvent } from 'react'

// Indentation for the code boxes, as in a code editor: Enter keeps the indent and adds one after
// a block opens (":" in Python, "{" elsewhere), Tab and Shift+Tab indent and un-indent lines,
// Backspace removes a whole level of spaces, and "}" moves back a level.

const UNIT = '    '
const ENDS_BLOCK = /^\s*(return|pass|break|continue|raise)\b/

type Edit = (next: string) => void

function put(area: HTMLTextAreaElement, edit: Edit, next: string, from: number, to = from) {
  edit(next)
  requestAnimationFrame(() => area.setSelectionRange(from, to))
}

/** Handles the key if it is about indentation; returns true when it did. */
export function codeKey(e: KeyboardEvent<HTMLTextAreaElement>, code: string, edit: Edit, language = 'python'): boolean {
  if (e.ctrlKey || e.metaKey || e.altKey || e.nativeEvent.isComposing) return false
  const area = e.currentTarget
  const { selectionStart: start, selectionEnd: end } = area
  const lineStart = code.lastIndexOf('\n', start - 1) + 1
  const python = language === 'python'

  if (e.key === 'Enter') {
    e.preventDefault()
    const line = code.slice(lineStart, start)
    const indent = line.match(/^[ \t]*/)![0]
    const bare = line.replace(/#.*$/, '').trimEnd()
    let inner = indent
    if (python ? bare.endsWith(':') : /[{[(]$/.test(line.trimEnd())) inner += UNIT
    else if (python && ENDS_BLOCK.test(line)) inner = indent.slice(0, Math.max(0, indent.length - UNIT.length))
    // Between "{" and "}": the closing one goes on its own line.
    if (!python && /\{\s*$/.test(line) && code[end] === '}') {
      const added = `\n${inner}\n${indent}`
      put(area, edit, code.slice(0, start) + added + code.slice(end), start + 1 + inner.length)
      return true
    }
    put(area, edit, code.slice(0, start) + '\n' + inner + code.slice(end), start + 1 + inner.length)
    return true
  }

  if (e.key === 'Tab') {
    e.preventDefault()
    const multi = code.slice(start, end).includes('\n')
    if (!e.shiftKey && !multi) {
      put(area, edit, code.slice(0, start) + UNIT + code.slice(end), start + UNIT.length)
      return true
    }
    // Indent or un-indent every line the selection touches.
    const blockEnd = code.indexOf('\n', end - (end > start && code[end - 1] === '\n' ? 1 : 0))
    const stop = blockEnd === -1 ? code.length : blockEnd
    const lines = code.slice(lineStart, stop).split('\n')
    let first = 0
    const changed = lines.map((l, i) => {
      if (!e.shiftKey) {
        if (i === 0) first = UNIT.length
        return UNIT + l
      }
      const removed = l.match(/^ {1,4}|^\t/)?.[0].length ?? 0
      if (i === 0) first = -removed
      return l.slice(removed)
    })
    const block = changed.join('\n')
    const next = code.slice(0, lineStart) + block + code.slice(stop)
    const from = multi ? lineStart : Math.max(lineStart, start + first)
    const to = multi ? lineStart + block.length : from
    put(area, edit, next, from, to)
    return true
  }

  if (e.key === 'Backspace' && start === end && start > lineStart) {
    const before = code.slice(lineStart, start)
    if (/^ +$/.test(before)) {
      e.preventDefault()
      const remove = before.length % UNIT.length || UNIT.length
      put(area, edit, code.slice(0, start - remove) + code.slice(end), start - remove)
      return true
    }
    return false
  }

  if (e.key === '}' && !python && start === end) {
    const before = code.slice(lineStart, start)
    if (/^ +$/.test(before) && before.length >= UNIT.length) {
      e.preventDefault()
      const kept = before.slice(UNIT.length)
      put(area, edit, code.slice(0, lineStart) + kept + '}' + code.slice(end), lineStart + kept.length + 1)
      return true
    }
  }
  return false
}
