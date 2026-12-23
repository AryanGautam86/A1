// Wikipedia allows web pages to ask it directly, so the backend lets the browser do it.
// https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy
const API = 'https://en.wikipedia.org/w/api.php'

/** Reads only: the action is always "query". Returns null if there is no answer. */
export async function askWikipedia(params: Record<string, string>): Promise<object | null> {
  const query = new URLSearchParams({ ...params, action: 'query', format: 'json', formatversion: '2', origin: '*' })
  try {
    const answer = await fetch(`${API}?${query}`, {
      headers: { 'Api-User-Agent': 'A1-Assistant/0.1' },
      credentials: 'omit',
      referrerPolicy: 'no-referrer',
      signal: AbortSignal.timeout(10_000),
    })
    return answer.ok ? await answer.json() : null
  } catch {
    return null
  }
}
