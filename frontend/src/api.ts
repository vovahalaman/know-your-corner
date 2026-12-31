// Every call to the Python server.

export type Place = { name: string; lat: number; lon: number; kind: 'neighborhood' | 'campus' }
export type Answer = { text: string; interaction_id: string | null; places: Place[] }
type Progress = { tool?: string; text?: string }

/** The agent may write "Anjos" for the place that the data calls "Anjos / Intendente". */
export const isPlace = (place: Place, written: string) => [place.name, ...place.name.split(/ \/ | \(/)].includes(written)

const FAILED = 'I couldn’t get an answer. Check your connection and try again.'

/** Sends a question. Calls onProgress while the answer is being written, then returns it, or why it failed. */
export async function ask(
  question: { chat_id: string; text: string; interaction_id: string | null },
  onProgress: (progress: Progress) => void,
): Promise<Answer | { error: string }> {
  try {
    const response = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(question),
    })
    if (!response.ok || !response.body) return { error: FAILED }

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
