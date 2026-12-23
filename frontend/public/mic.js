// Passes the sound of the microphone on in pieces of 0.1 seconds.
class Mic extends AudioWorkletProcessor {
  constructor() {
    super()
    this.piece = new Int16Array(1600)
    this.used = 0
  }

  process([input]) {
    for (const sample of input[0] ?? []) {
      this.piece[this.used++] = Math.max(-1, Math.min(1, sample)) * 32767
      if (this.used === this.piece.length) {
        this.port.postMessage(this.piece.slice())
        this.used = 0
      }
    }
    return true
  }
}

registerProcessor('mic', Mic)
