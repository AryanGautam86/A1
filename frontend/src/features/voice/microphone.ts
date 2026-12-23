/** Says why the microphone does not work, and what to do about it. */
export function microphoneProblem(error: unknown): string {
  // Small browsers inside other programs, such as VS Code, do not pass the microphone on.
  if (/Electron|Code\//.test(navigator.userAgent)) {
    return `This small browser cannot use the microphone. Open ${location.origin} in Edge or Chrome.`
  }
  const name = error instanceof DOMException ? error.name : ''
  if (name === 'NotAllowedError') {
    return 'The microphone is blocked. Click the icon to the left of the web address, allow the microphone, then try again.'
  }
  if (name === 'NotFoundError') return 'No microphone was found. Connect one, then try again.'
  if (name === 'NotReadableError') {
    return 'Another program is using the microphone. Close it, then try again.'
  }
  return 'The microphone did not start. Please try again, in Edge or Chrome.'
}
