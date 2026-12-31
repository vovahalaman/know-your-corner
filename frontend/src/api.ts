// Every call to the Python server.

export type Place = { name: string; lat: number; lon: number; kind: 'neighborhood' | 'campus' }
export type Finding = { text: string; action: string | null; source: string | null }
export type Report = {
  facts: Record<string, string>
  over_limit: Finding[]
  ask: Finding[]
  ai_spotted: Finding[]
  unchecked: string[]
  checked_on: string
}
export type Answer = {
  text: string
  interaction_id: string | null
  places: Place[]
  report?: Report // the contract was checked
  pending?: string // set: text is a yes/no question, and this goes back to Python with the answer
  saved?: boolean // only for a logged-in user
}
export type OnProgress = (progress: { tool?: string; text?: string }) => void

/** The agent may write "Anjos" for the place that the data calls "Anjos / Intendente". */
export const isPlace = (place: { name: string }, written: string) => [place.name, ...place.name.split(/ \/ | \(/)].includes(written)

type Result<T> = { ok: true; data: T } | { ok: false; status: number } // status 0: Python can't be reached

async function call<T>(path: string, method = 'GET', body?: object): Promise<Result<T>> {
  try {
    const response = await fetch(path, {
      method,
      headers: body && { 'Content-Type': 'application/json' },
      body: body && JSON.stringify(body),
    })
    if (!response.ok) return { ok: false, status: response.status }
    return { ok: true, data: response.status === 204 ? undefined : await response.json() }
  } catch {
    return { ok: false, status: 0 }
  }
}

/** Like call(), for when only the answer matters: undefined means it didn't work. */
async function get<T>(...args: Parameters<typeof call>) {
  const result = await call<T>(...args)
  return result.ok ? result.data : undefined
}

export type Me = { name: string | null; picture: string | null; login: boolean } // login: false when Google login is not set up
export type ChatTitle = { id: string; title: string }
export type OldTurn = { question: string; text: string; places: Place[]; checked_contract: boolean }
export type SavedPlace = { name: string; rent: { min: number; max: number } | null }

export const getMe = () => get<Me>('/api/me')
export const listChats = () => get<ChatTitle[]>('/api/chats')
export const loadChat = (id: string) => call<OldTurn[]>(`/api/chats/${encodeURIComponent(id)}`)
export const deleteChat = async (id: string) => (await call(`/api/chats/${id}`, 'DELETE')).ok
export const listPlaces = () => get<SavedPlace[]>('/api/places')
export const savePlace = (name: string, saved: boolean) => get<SavedPlace[]>('/api/places', 'POST', { name, saved })

/** Everything saved for this user: chats, places and what the agent remembers. */
export const deleteData = async () => (await call('/api/account', 'DELETE')).ok

export async function logOut() {
  await call('/api/auth/logout', 'POST')
  location.assign('/chat') // a fresh page, so nothing of this user stays on the screen
}

const FAILED = 'I couldn’t get an answer. Check your connection and try again.'

/** Status 429 is the daily limit: Python sends the sentence to show. */
const whyNot = async (response: Response, otherwise: string): Promise<string> =>
  response.status === 429 ? (await response.json()).detail : otherwise

/** What Python read from a contract. The page only passes it on with each question. */
export type Contract = { is_rental_contract: boolean }

export async function readContract(chatId: string, pdf: File): Promise<Contract | { error: string }> {
  const unread = 'I couldn’t read that contract. Please try again.'
  try {
    const response = await fetch(`/api/contract?chat_id=${chatId}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/pdf' },
      body: pdf,
    })
    return response.ok ? await response.json() : { error: await whyNot(response, unread) }
  } catch {
    return { error: unread }
  }
}

type Question = { chat_id: string; text: string; interaction_id: string | null; contract?: Contract }

/** Sends a question. */
export const ask = (question: Question, onProgress: OnProgress) =>
  stream('/api/chat', question, onProgress)

/** Answers a yes/no question from the agent. */
export const confirm = (decision: { pending: string; approved: boolean; contract?: Contract }, onProgress: OnProgress) =>
  stream('/api/confirm', decision, onProgress)

/** Calls onProgress while the answer is being written, then returns it, or why it failed. */
async function stream(path: string, body: object, onProgress: OnProgress): Promise<Answer | { error: string }> {
  try {
    const response = await fetch(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
    if (!response.ok || !response.body) return { error: await whyNot(response, FAILED) }

    // Python sends one line of JSON per event. A piece of the stream can end in the middle of a line.
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
    let rest = ''
    while (true) {
      const { value, done } = await reader.read()
      if (done) return { error: FAILED } // it stopped before the answer was complete
      const lines = (rest + value).split('\n')
      rest = lines.pop()!
      for (const line of lines) {
        const event = JSON.parse(line)
        if (event.done) return event.done
        if (event.error) return { error: event.error }
        onProgress(event)
      }
    }
  } catch {
    return { error: FAILED }
  }
}
