import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useLocation, useNavigate } from 'react-router'
import { AnswerText } from './AnswerText'
import { ask, type Place } from './api'
import { Icon } from './Icon'
import { PlacesMap } from './PlacesMap'
import { steadyText } from './steadyText'

type Turn = {
  question: string
  status?: string // what the agent is doing, until its first words arrive
  text: string
  places: Place[]
  error?: string
  busy: boolean
}

// What the student sees while one of the agent's tools runs.
const STEPS: Record<string, string> = {
  find_campus: 'Finding your campus',
  list_neighborhoods: 'Looking through neighborhoods',
  get_neighborhood: 'Reading about the neighborhood',
  direct_routes: 'Checking commute times',
  list_residences: 'Looking up student residences',
  get_living_costs: 'Checking living costs',
  get_safety_info: 'Checking safety information',
  save_to_shortlist: 'Saving the place',
  get_shortlist: 'Opening your saved places',
  remove_from_shortlist: 'Updating your saved places',
  update_profile: 'Remembering that',
  forget_profile: 'Updating what I remember',
  analyse_contract: 'Checking your contract against the law',
  get_contract_clauses: 'Looking through your contract',
}

function Reply({ turn }: { turn: Turn }) {
  const [hot, setHot] = useState<string>() // the place the mouse is on
  return (
    <>
      <div className="reply" aria-live="polite" aria-busy={turn.busy}>
        {turn.text && <AnswerText text={turn.text} writing={turn.busy} onPoint={setHot} />}
        {turn.error && <p>{turn.error}</p>}
      </div>
      {turn.places.length > 0 && <PlacesMap places={turn.places} hot={hot} />}
    </>
  )
}

export function Conversation() {
  const [turns, setTurns] = useState<Turn[]>([])
  const [text, setText] = useState('')
  const [chatId] = useState(() => crypto.randomUUID())
  const interactionId = useRef<string | null>(null)
  const lastTurn = useRef<HTMLElement>(null)
  const busy = turns.at(-1)?.busy ?? false

  async function send(question: string, before = turns) {
    const change = (part: Partial<Turn>) => setTurns((all) => [...all.slice(0, -1), { ...all.at(-1)!, ...part }])
    setTurns([...before, { question, status: 'Thinking', text: '', places: [], busy: true }])
    const writer = steadyText((shown) => change({ status: undefined, text: shown }))
    const answer = await ask({ chat_id: chatId, text: question, interaction_id: interactionId.current }, (progress) => {
      if (progress.text) return writer.write(progress.text)
      writer.stop()
      change({ status: STEPS[progress.tool!] ?? 'Looking things up', text: '' })
    })
    if ('error' in answer) {
      writer.stop()
      return change({ busy: false, status: undefined, text: '', error: answer.error })
    }
    interactionId.current = answer.interaction_id
    await writer.finish(answer.text)
    change({ busy: false, places: answer.places })
  }

  // A question typed on the homepage is asked once, and not again after a reload.
  const location = useLocation()
  const navigate = useNavigate()
  const sentFirst = useRef(false)
  useEffect(() => {
    const question = location.state?.question
    if (!question || sentFirst.current) return
    sentFirst.current = true
    navigate('/chat', { replace: true })
    send(question)
  }, [])

  // Each new question moves to the top, so its answer is read from the first line.
  useEffect(() => {
    const still = matchMedia('(prefers-reduced-motion: reduce)').matches
    if (turns.length) lastTurn.current?.scrollIntoView({ behavior: still ? 'auto' : 'smooth' })
  }, [turns.length])

  function submit(e: FormEvent) {
    e.preventDefault()
    const question = text.trim()
    if (!question || busy) return
    setText('')
    send(question)
  }

  return (
    <>
      <div className="scroll">
        {turns.length === 0 ? (
          <div className="col start">
            <h1>Welcome!</h1>
            <div className="starters">
              <button type="button" className="starter" onClick={() => send('Help me find a neighborhood.')}>
                <span className="pic" aria-hidden="true">
                  <img src="/map-card.jpg" alt="" />
                  <span className="pin" style={{ left: '50%', top: '66%' }}><i /><b>Anjos</b></span>
                  <span className="pin left" style={{ left: '40%', top: '26%' }}><i /><b>Arroios</b></span>
                </span>
                <span className="words">
                  <strong>Find a neighborhood</strong>
                  <span>By your campus and your budget.</span>
                </span>
              </button>
            </div>
            <p className="credit">
              Journey times from <a href="https://transitous.org/sources/">Transitous</a>, map data ©{' '}
              <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>
            </p>
          </div>
        ) : (
          <div className="col">
            {turns.map((turn, i) => {
              const last = i === turns.length - 1
              const names = turn.places.filter((p) => p.kind === 'neighborhood').map((p) => p.name)
              return (
                <article key={i} className="turn" ref={last ? lastTurn : undefined}>
                  <p className="asked">{turn.question}</p>
                  <p role="status">
                    {turn.status && <span className="step"><span>{turn.status}</span></span>}
                  </p>
                  <Reply turn={turn} />
                  {last && turn.error && (
                    <button type="button" className="chip" onClick={() => send(turn.question, turns.slice(0, -1))}>
                      Try again
                    </button>
                  )}
                  {last && names.length > 0 && (
                    <div className="next">
                      <button type="button" className="chip" onClick={() => send(`What would ${names[0]} cost in total?`)}>
                        What would {names[0]} cost in total?
                      </button>
                      {names.length > 1 && (
                        <button type="button" className="chip" onClick={() => send(`Compare ${names[0]} and ${names[1]}`)}>
                          Compare {names[0]} and {names[1]}
                        </button>
                      )}
                    </div>
                  )}
                </article>
              )
            })}
          </div>
        )}
      </div>

      <div className="dock">
        <form className="ask col" onSubmit={submit}>
          <input
            value={text}
            onChange={(e) => setText(e.target.value)}
            maxLength={4000}
            aria-label="Your question"
            autoComplete="off"
            placeholder="Ask about living in Lisbon"
          />
          <button aria-label="Ask" disabled={busy}>
            <Icon name="send" width={2.6} />
          </button>
        </form>
      </div>
    </>
  )
}
