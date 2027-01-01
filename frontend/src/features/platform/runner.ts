// Runs a person's program in their own browser, on given inputs, and returns what it printed.
//
// The program runs in a worker inside a sandboxed frame without A1's origin, so it cannot use the
// person's login (a question's starter code comes from another person). A program that runs too
// long is stopped by removing the frame. Python comes from Pyodide, loaded once from jsDelivr.
// C and C++ are compiled by Clang built for WebAssembly (YoWASP, about 20 MB, loaded once from
// jsDelivr the first time) and the program runs as WebAssembly with a small WASI layer.

export type Language = 'python' | 'javascript' | 'c' | 'cpp'
export const LANGUAGES: Language[] = ['python', 'javascript', 'cpp', 'c']
export const LANGUAGE_NAME: Record<Language, string> = { python: 'Python', javascript: 'JavaScript', cpp: 'C++', c: 'C' }
export const LANGUAGE_HINT: Record<Language, string> = {
  python: 'Read with input(), write with print().',
  javascript: 'Read with readline() or input, write with console.log().',
  cpp: 'Read with cin, write with cout. <bits/stdc++.h> works.',
  c: 'Read with scanf, write with printf.',
}
export type RunResult = { output: string; error: string; verdict: 'done' | 'error' | 'time' | 'not run'; ms: number }

const PYODIDE = 'https://cdn.jsdelivr.net/pyodide/v0.29.5/full/'
const MOST_OUTPUT = 64 * 1024
const CLANG = 'https://cdn.jsdelivr.net/npm/@yowasp/clang@22.0.0-git20695-13/gen/bundle.js'

// Many contest programs start with #include <bits/stdc++.h>, which Clang's library does not have.
const EVERYTHING_HEADER = [
  'algorithm', 'array', 'bitset', 'cassert', 'cctype', 'climits', 'cmath', 'cstdint', 'cstdio', 'cstdlib',
  'cstring', 'deque', 'functional', 'iomanip', 'iostream', 'iterator', 'limits', 'list', 'map', 'numeric',
  'queue', 'set', 'sstream', 'stack', 'string', 'tuple', 'unordered_map', 'unordered_set', 'utility', 'vector',
  'chrono', 'random', 'optional', 'string_view', 'memory', 'bit', 'cstddef',
].map((name) => `#include <${name}>`).join('\n')

const PYTHON_RUNNER = `
import sys, io, traceback
def __a1_run(code, data):
    out = io.StringIO()
    old = sys.stdin, sys.stdout, sys.stderr
    sys.stdin, sys.stdout, sys.stderr = io.StringIO(data), out, out
    error = ''
    try:
        exec(compile(code, 'main.py', 'exec'), {'__name__': '__main__'})
    except SystemExit:
        pass
    except BaseException as e:
        lines = traceback.format_exception(type(e), e, e.__traceback__)
        error = ''.join(l for l in lines if 'exec(compile' not in l and '__a1_run' not in l)
    finally:
        sys.stdin, sys.stdout, sys.stderr = old
    return out.getvalue(), error
`

// The worker: runs one program on each input in turn and reports every test.
const WORKER = `
let py = null
async function python() {
  if (!py) {
    const { loadPyodide } = await import('${PYODIDE}pyodide.mjs')
    py = await loadPyodide({ indexURL: '${PYODIDE}' })
    py.runPython(${JSON.stringify(PYTHON_RUNNER)})
  }
  return py
}
function runJs(code, input) {
  const out = []
  const lines = input.split('\\n')
  let at = 0
  const print = (...parts) => out.push(parts.map((p) => typeof p === 'string' ? p : JSON.stringify(p) ?? String(p)).join(' '))
  const fakeConsole = { log: print, info: print, warn: print, error: print }
  const readline = () => (at < lines.length ? lines[at++] : '')
  const require = (name) => {
    if (name === 'fs') return { readFileSync: () => input }
    if (name === 'readline') throw new Error('Use readline() or input, which hold the whole input.')
    throw new Error('Cannot use ' + name + ' here.')
  }
  let error = ''
  try {
    new Function('input', 'readline', 'print', 'console', 'require', code)(input, readline, print, fakeConsole, require)
  } catch (e) {
    error = (e && e.stack) ? String(e.stack).split('\\n').slice(0, 4).join('\\n') : String(e)
  }
  return [out.join('\\n') + (out.length ? '\\n' : ''), error]
}
let clang = null
async function compile(language, code) {
  if (!clang) clang = await import('${CLANG}')
  postMessage({ type: 'compiling' })
  const name = language === 'c' ? 'main.c' : 'main.cpp'
  const args = language === 'c'
    ? ['clang', '-O2', '-std=c17', name, '-o', 'main.wasm', '-lm', '-Wl,-z,stack-size=16777216']
    : ['clang++', '-O2', '-std=c++20', '-fno-exceptions', '-I.', name, '-o', 'main.wasm', '-Wl,-z,stack-size=16777216']
  const decoder = new TextDecoder()
  let said = ''
  let built
  try {
    built = await clang.runClang(args, { [name]: code, bits: { 'stdc++.h': ${JSON.stringify(EVERYTHING_HEADER)} } },
      { decodeASCII: false, stderr: (bytes) => { if (bytes) said += decoder.decode(bytes, { stream: true }) } })
  } catch (e) {
    const error = new Error(said.trim() || String(e && e.message || e))
    error.compile = true
    throw error
  }
  return WebAssembly.compile(built['main.wasm'])
}
// Runs a compiled program once: stdin is the input, stdout is collected. Only what a program
// that reads and prints needs; everything else answers "not supported".
function runWasm(module, input) {
  const stdin = new TextEncoder().encode(input)
  let at = 0, size = 0, memory, errors = ''
  const chunks = []
  const decoder = new TextDecoder()
  const view = () => new DataView(memory.buffer)
  class Exit { constructor(code) { this.code = code } }
  const io = (iovs, count, each) => {
    const v = view()
    let total = 0
    for (let i = 0; i < count; i++) {
      const done = each(v.getUint32(iovs + 8 * i, true), v.getUint32(iovs + 8 * i + 4, true))
      total += done.moved
      if (done.stop) break
    }
    return total
  }
  const wasi = {
    fd_write(fd, iovs, count, written) {
      if (fd !== 1 && fd !== 2) return 8
      const total = io(iovs, count, (pointer, length) => {
        const bytes = new Uint8Array(memory.buffer, pointer, length)
        if (fd === 1 && size < ${MOST_OUTPUT}) { chunks.push(bytes.slice()); size += length }
        if (fd === 2 && errors.length < 4000) errors += decoder.decode(bytes)
        return { moved: length }
      })
      view().setUint32(written, total, true)
      return 0
    },
    fd_read(fd, iovs, count, read) {
      if (fd !== 0) return 8
      const total = io(iovs, count, (pointer, length) => {
        const part = stdin.subarray(at, at + length)
        new Uint8Array(memory.buffer, pointer, part.length).set(part)
        at += part.length
        return { moved: part.length, stop: part.length < length }
      })
      view().setUint32(read, total, true)
      return 0
    },
    fd_fdstat_get(fd, out) {
      if (fd > 2) return 8
      const v = view()
      v.setUint8(out, 2); v.setUint16(out + 2, 0, true)
      v.setBigUint64(out + 8, 0xffffffffffffffffn, true); v.setBigUint64(out + 16, 0xffffffffffffffffn, true)
      return 0
    },
    proc_exit(code) { throw new Exit(code) },
    args_sizes_get(count, bytes) { view().setUint32(count, 0, true); view().setUint32(bytes, 0, true); return 0 },
    args_get() { return 0 },
    environ_sizes_get(count, bytes) { view().setUint32(count, 0, true); view().setUint32(bytes, 0, true); return 0 },
    environ_get() { return 0 },
    clock_time_get(id, precision, out) { view().setBigUint64(out, BigInt(Math.round(performance.now() * 1e6)), true); return 0 },
    clock_res_get(id, out) { view().setBigUint64(out, 1000n, true); return 0 },
    random_get(pointer, length) {
      for (let i = 0; i < length; i += 65536) crypto.getRandomValues(new Uint8Array(memory.buffer, pointer + i, Math.min(65536, length - i)))
      return 0
    },
    fd_prestat_get() { return 8 },
    fd_prestat_dir_name() { return 8 },
    fd_close() { return 0 },
    fd_seek() { return 70 },
    sched_yield() { return 0 },
  }
  const imports = { wasi_snapshot_preview1: new Proxy(wasi, { get: (all, name) => all[name] || (() => 52) }) }
  const instance = new WebAssembly.Instance(module, imports)
  memory = instance.exports.memory
  let error = ''
  try {
    instance.exports._start()
  } catch (e) {
    if (e instanceof Exit) { if (e.code) error = 'The program ended with exit code ' + e.code + '.' }
    else error = 'The program crashed: ' + (e && e.message || e) + (errors ? '\\n' + errors : '')
  }
  const all = new Uint8Array(size)
  let offset = 0
  for (const chunk of chunks) { all.set(chunk, offset); offset += chunk.length }
  return [decoder.decode(all), error]
}
onmessage = async ({ data }) => {
  try {
    const runner = data.language === 'python' ? (await python()).globals.get('__a1_run') : null
    const program = data.language === 'c' || data.language === 'cpp' ? await compile(data.language, data.code) : null
    postMessage({ type: 'ready' })
    for (let i = 0; i < data.inputs.length; i++) {
      postMessage({ type: 'begin', index: i })
      const started = performance.now()
      let output, error
      if (program) {
        ;[output, error] = runWasm(program, data.inputs[i])
      } else if (runner) {
        const answer = runner(data.code, data.inputs[i])
        ;[output, error] = answer.toJs()
        answer.destroy()
      } else {
        ;[output, error] = runJs(data.code, data.inputs[i])
      }
      postMessage({ type: 'result', index: i, output, error, ms: Math.round(performance.now() - started) })
    }
    postMessage({ type: 'done' })
  } catch (e) {
    postMessage({ type: 'failed', error: String(e && e.message || e), compile: Boolean(e && e.compile) })
  }
}
`

// The frame only passes messages between A1's page and the worker.
const FRAME = `<!DOCTYPE html><script>
const worker = new Worker(URL.createObjectURL(new Blob([${JSON.stringify(WORKER)}], { type: 'text/javascript' })))
worker.onmessage = ({ data }) => parent.postMessage({ a1Runner: true, ...data }, '*')
worker.onerror = (e) => parent.postMessage({ a1Runner: true, type: 'failed', error: e.message || 'The program could not start.' }, '*')
addEventListener('message', ({ data }) => worker.postMessage(data))
parent.postMessage({ a1Runner: true, type: 'frame' }, '*')
</script>`

let frame: HTMLIFrameElement | null = null
let frameReady: Promise<HTMLIFrameElement> | null = null
let busy = false
let loaded = new Set<Language>() // languages ready in the current frame

function openFrame(): Promise<HTMLIFrameElement> {
  if (frameReady) return frameReady
  frameReady = new Promise((resolve, reject) => {
    const made = document.createElement('iframe')
    made.sandbox.add('allow-scripts')
    made.hidden = true
    made.title = 'Code runner'
    made.srcdoc = FRAME
    const heard = ({ source, data }: MessageEvent) => {
      if (source !== made.contentWindow || !data?.a1Runner || data.type !== 'frame') return
      removeEventListener('message', heard)
      clearTimeout(late)
      resolve(made)
    }
    const late = setTimeout(() => {
      removeEventListener('message', heard)
      closeFrame()
      reject(new Error('The code runner did not start. Reload the page and try again.'))
    }, 10_000)
    addEventListener('message', heard)
    document.body.append(made)
    frame = made
  })
  return frameReady
}

function closeFrame() {
  frame?.remove()
  frame = null
  frameReady = null
  loaded = new Set()
}

type Run = {
  language: Language
  code: string
  inputs: string[]
  seconds: number
  onStatus?: (status: string) => void
}

/** Runs the program on every input. A test that runs too long stops the rest. */
export async function runProgram({ language, code, inputs, seconds, onStatus }: Run): Promise<RunResult[]> {
  if (busy) throw new Error('A program is already running.')
  busy = true
  const results: RunResult[] = inputs.map(() => ({ output: '', error: '', verdict: 'not run', ms: 0 }))
  try {
    const compiled = language === 'c' || language === 'cpp'
    if (loaded.has(language) || language === 'javascript') onStatus?.(compiled ? 'Compiling…' : 'Running…')
    else onStatus?.(compiled ? 'Loading the C/C++ compiler (the first time downloads about 20 MB)…'
      : 'Loading Python (the first time takes a few seconds)…')
    const target = await openFrame()
    await new Promise<void>((resolve, reject) => {
      let timer: ReturnType<typeof setTimeout> | undefined
      let current = -1
      const stop = (problem?: Error) => {
        clearTimeout(timer)
        removeEventListener('message', heard)
        if (problem) reject(problem)
        else resolve()
      }
      const wait = (ms: number, onLate: () => void) => {
        clearTimeout(timer)
        timer = setTimeout(onLate, ms)
      }
      const heard = ({ source, data }: MessageEvent) => {
        if (source !== target.contentWindow || !data?.a1Runner) return
        if (data.type === 'compiling') {
          loaded.add(language)
          onStatus?.('Compiling…')
        } else if (data.type === 'ready') {
          loaded.add(language)
          onStatus?.('Running…')
        } else if (data.type === 'begin') {
          current = data.index
          wait(seconds * 1000 + 250, () => {
            results[current] = { output: '', error: `Stopped after ${seconds} seconds.`, verdict: 'time', ms: seconds * 1000 }
            closeFrame() // the only way to stop a program that never ends
            stop()
          })
        } else if (data.type === 'result') {
          clearTimeout(timer)
          const output = String(data.output ?? '')
          results[data.index] = {
            output: output.length > MOST_OUTPUT ? output.slice(0, MOST_OUTPUT) : output,
            error: String(data.error ?? ''),
            verdict: data.error ? 'error' : 'done',
            ms: data.ms,
          }
        } else if (data.type === 'done') {
          stop()
        } else if (data.type === 'failed') {
          if (data.compile) {
            stop(new Error(`Compile error:\n${data.error}`))
            return
          }
          closeFrame()
          stop(new Error(language === 'python'
            ? `Python could not load: ${data.error}. Check the internet and try again.`
            : compiled ? `The C/C++ compiler could not load: ${data.error}. Check the internet and try again.`
            : String(data.error)))
        }
      }
      addEventListener('message', heard)
      // Loading Python or the compiler can take a while on a slow connection.
      wait(compiled ? 240_000 : 90_000, () => {
        closeFrame()
        stop(new Error('Running took too long to begin. Check the internet and try again.'))
      })
      target.contentWindow?.postMessage({ language, code, inputs }, '*')
    })
    return results
  } finally {
    busy = false
    onStatus?.('')
  }
}

/** Equal apart from spaces at the ends of lines and empty lines at the end, as the server checks. */
export function sameOutput(got: string, expected: string) {
  const lines = (text: string) => {
    const found = text.replace(/\r\n/g, '\n').split('\n').map((line) => line.trimEnd())
    while (found.length && !found[found.length - 1]) found.pop()
    return found.join('\n')
  }
  return lines(got) === lines(expected)
}
