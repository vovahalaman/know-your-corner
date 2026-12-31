import { useEffect, useRef, useState, type ChangeEvent, type FormEvent } from 'react'
import { useLocation, useNavigate } from 'react-router'
import { AnswerText } from './AnswerText'
import { ask, confirm, isPlace, loadChat, readContract, type Answer, type Contract, type OnProgress, type Place, type Report } from './api'
import { Icon } from './Icon'
import { PlacesMap } from './PlacesMap'
import { ReportCard } from './ReportCard'
import { steadyText } from './steadyText'

type Turn = {
  question: string
  pdf?: File // a contract sent with the question
  consent?: boolean // the PDF is still only in the page, until the user agrees to send it
  status?: string // what the agent is doing, until its first words arrive
  text: string
  places: Place[]
  report?: Report
  checked_contract?: boolean // a reopened chat: there was a report, but it is never saved
  error?: string
  pending?: string // the agent waits for a yes or no
  unsaved?: boolean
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
  thinking: 'Thinking',
  read_contract: 'Reading your contract',
  analyse_contract: 'Checking your contract against the law',
  get_contract_clauses: 'Looking through your contract',
}

const MAX_PDF = 10 * 1024 * 1024 // bytes, the same limit as in Python

const CONSENT =
  'To read your contract, I need to send it to Google Gemini. It may contain names, ID numbers and addresses, so black ' +
  'those out first if you can. Know Your Corner won’t save the file. The results (rent, dates, any problems and a short ' +
  'summary of each clause, without names) stay in this chat for your questions. Continue?'

type Saving = {
  isSaved: (place: Place) => boolean
  onSave?: (name: string) => void // missing: login is not set up, so nobody can save
}

function Reply({ turn, isSaved, onSave }: { turn: Turn } & Saving) {
  const [hot, setHot] = useState<string>() // the place the mouse is on
  function bookmark(name: string) {
    const place = turn.places.find((p) => p.kind === 'neighborhood' && isPlace(p, name))
    return place && onSave && (
      <button type="button" className="icon save" aria-label={`Save ${name}`} aria-pressed={isSaved(place)} onClick={() => onSave(place.name)}>
        <Icon name="save" width={2} />
      </button>
    )
  }
  return (
    <>
      <div className="reply" aria-live="polite" aria-busy={turn.busy}>
        {turn.text && <AnswerText text={turn.text} writing={turn.busy} onPoint={setHot} bookmark={bookmark} />}
        {turn.error && <p>{turn.error}</p>}
        {turn.checked_contract && <p className="sources">The full report isn’t saved. Add the PDF again to see it.</p>}
        {turn.unsaved && <p className="sources">Couldn’t save this answer to your chats.</p>}
      </div>
      {turn.report && <ReportCard report={turn.report} />}
      {turn.places.length > 0 && <PlacesMap places={turn.places} hot={hot} />}
    </>
  )
}

type Props = {
  chatId: string
  saved: boolean // the chat is in the database, so its messages are loaded first
  name?: string
  onAnswer: () => void
} & Saving

const LOAD_PROBLEMS: Record<number, string> = {
  401: 'Log in to open this chat.',
  404: 'This chat doesn’t exist, or it belongs to another account.',
  422: 'This chat doesn’t exist, or it belongs to another account.',
}

export function Conversation({ chatId, saved, name, onAnswer, isSaved, onSave }: Props) {
  const [turns, setTurns] = useState<Turn[]>([])
  const [text, setText] = useState('')
  const [loading, setLoading] = useState(saved)
  const [problem, setProblem] = useState('')
  const interactionId = useRef<string | null>(null)
  const lastTurn = useRef<HTMLElement>(null)
  const onScreen = useRef(true)
  const contract = useRef<{ pdf: File; facts: Contract }>(undefined) // only in this page's memory: a reload forgets it
  const picker = useRef<HTMLInputElement>(null)
  const [fileProblem, setFileProblem] = useState('')
  const waiting = Boolean(turns.at(-1)?.pending || turns.at(-1)?.consent)
  const busy = loading || Boolean(problem) || waiting || (turns.at(-1)?.busy ?? false)

  async function run(question: string, before: Turn[], start: (onProgress: OnProgress) => Promise<Answer | { error: string }>, pdf?: File) {
    const change = (part: Partial<Turn>) => setTurns((all) => [...all.slice(0, -1), { ...all.at(-1)!, ...part }])
    setFileProblem('')
    setTurns([...before, { question, pdf, status: 'Thinking', text: '', places: [], busy: true }])
    const writer = steadyText((shown) => change({ status: undefined, text: shown }))
    const answer = await start((progress) => {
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
    change({ busy: false, places: answer.places, report: answer.report, pending: answer.pending, unsaved: answer.saved === false })
    onAnswer()
    // Now the chat has its own address, so a reload opens it again.
    if (answer.saved && onScreen.current) navigate(`/chat/${chatId}`, { replace: true })
  }

  const askAgent = (question: string, onProgress: OnProgress) =>
    ask({ chat_id: chatId, text: question, interaction_id: interactionId.current, contract: contract.current?.facts }, onProgress)

  const send = (question: string, before = turns) =>
    run(question, before, (onProgress) => askAgent(question, onProgress))

  /** Reads the PDF of the last turn, then asks about it. */
  const sendContract = (question: string, pdf: File) =>
    run(question, turns.slice(0, -1), async (onProgress) => {
      if (contract.current?.pdf !== pdf) {
        contract.current = undefined // a new file replaces the old one, even if it can't be read
        onProgress({ tool: 'read_contract' })
        const facts = await readContract(chatId, pdf)
        if (!facts) return { error: 'I couldn’t read that contract. Please try again.' }
        if (!facts.is_rental_contract) {
          return { text: 'That doesn’t look like a rental contract.', interaction_id: interactionId.current, places: [] }
        }
        contract.current = { pdf, facts }
        onProgress({ tool: 'thinking' })
      }
      return askAgent(question, onProgress)
    }, pdf)

  async function pick(e: ChangeEvent<HTMLInputElement>) {
    const pdf = e.target.files?.[0]
    e.target.value = '' // so the same file can be picked again
    if (!pdf || busy) return
    if (pdf.size > MAX_PDF) return setFileProblem('That PDF is larger than 10 MB.')
    if ((await pdf.slice(0, 5).text()) !== '%PDF-') return setFileProblem('That file isn’t a valid PDF.')
    setFileProblem('')
    setTurns([...turns, { question: '', pdf, consent: true, text: CONSENT, places: [], busy: false }])
  }

  const decide = (turn: Turn, approved: boolean) =>
    run(turn.question, turns.slice(0, -1), (onProgress) => confirm({ pending: turn.pending!, approved, contract: contract.current?.facts }, onProgress))

  useEffect(() => {
    onScreen.current = true
    return () => { onScreen.current = false }
  }, [])

  async function load() {
    setLoading(true)
    setProblem('')
    const result = await loadChat(chatId)
    if (!onScreen.current) return
    setLoading(false)
    if (!result.ok) return setProblem(LOAD_PROBLEMS[result.status] ?? 'Couldn’t open this chat. Check your connection.')
    opened.current = true
    setTurns(result.data.map((turn) => ({ ...turn, busy: false })))
  }
  const opened = useRef(false) // an opened chat starts at its last answer, without scrolling through the others
  useEffect(() => { if (saved) load() }, [])

  // A question typed on the homepage is asked once, and not again after a reload.
  const location = useLocation()
  const navigate = useNavigate()
  const sentFirst = useRef(false)
  useEffect(() => {
    const question = location.state?.question
    if (!question || sentFirst.current) return
    sentFirst.current = true
    navigate('/chat', { replace: true, state: { id: chatId } })
    send(question)
  }, [])

  // Each new question moves to the top, so its answer is read from the first line.
  useEffect(() => {
    const still = matchMedia('(prefers-reduced-motion: reduce)').matches
    if (turns.length) lastTurn.current?.scrollIntoView({ behavior: still || opened.current ? 'auto' : 'smooth' })
    if (turns.length) opened.current = false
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
        {loading || problem ? (
          <div className="col turn">
            <p role="status">{loading && <span className="step"><span>Opening the chat</span></span>}</p>
            {problem && <p role="alert">{problem}</p>}
            {problem.startsWith('Couldn’t') && <button type="button" className="chip" onClick={load}>Try again</button>}
          </div>
        ) : turns.length === 0 ? (
          <div className="col start">
            <h1>Welcome{name && `, ${name}`}!</h1>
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
              <button type="button" className="starter" onClick={() => picker.current?.click()}>
                <span className="pic" aria-hidden="true">
                  <span className="paper">
                    <i style={{ width: '70%' }} /><i style={{ width: '92%' }} />
                    <mark>5. Deposit: three months</mark>
                    <i style={{ width: '84%' }} /><i style={{ width: '60%' }} />
                  </span>
                </span>
                <span className="words">
                  <strong>Check my contract</strong>
                  <span>Add the PDF, even in Portuguese.</span>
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
                  {turn.pdf && <p className="asked file"><Icon name="clip" width={2} /><span>{turn.pdf.name}</span></p>}
                  {turn.question && <p className="asked">{turn.question}</p>}
                  <p role="status">
                    {turn.status && <span className="step"><span>{turn.status}</span></span>}
                  </p>
                  <Reply turn={turn} isSaved={isSaved} onSave={onSave} />
                  {last && turn.consent && (
                    <div className="choices">
                      <button type="button" className="pill" onClick={() => { setText(''); sendContract(text.trim() || 'Check my contract.', turn.pdf!) }}>
                        Yes, read it
                      </button>
                      <button type="button" className="chip" onClick={() => setTurns(turns.slice(0, -1))}>No, remove it</button>
                    </div>
                  )}
                  {last && turn.pending && (
                    <div className="choices">
                      <button type="button" className="pill" onClick={() => decide(turn, true)}>Yes</button>
                      <button type="button" className="chip" onClick={() => decide(turn, false)}>No</button>
                    </div>
                  )}
                  {last && turn.error && (
                    <button type="button" className="chip" onClick={() => (turn.pdf ? sendContract(turn.question, turn.pdf) : send(turn.question, turns.slice(0, -1)))}>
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
        {fileProblem && <p className="col file-problem" role="alert">{fileProblem}</p>}
        <form className="ask col" onSubmit={submit}>
          <input ref={picker} type="file" accept="application/pdf,.pdf" hidden onChange={pick} />
          <button type="button" className="icon attach" aria-label="Add your contract (PDF)" disabled={busy} onClick={() => picker.current?.click()}>
            <Icon name="clip" size={22} width={2} />
          </button>
          <input
            value={text}
            onChange={(e) => setText(e.target.value)}
            maxLength={4000}
            aria-label="Your question"
            autoComplete="off"
            placeholder={waiting ? 'Answer yes or no first' : 'Ask about living in Lisbon'}
          />
          <button className="send" aria-label="Ask" disabled={busy}>
            <Icon name="send" width={2.6} />
          </button>
        </form>
      </div>
    </>
  )
}
