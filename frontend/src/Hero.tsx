import { useEffect, useRef, useState, type RefObject } from 'react'
import { Link } from 'react-router'
import { useMe } from './useMe'

const WORDS = ['neighborhoods', 'rent', 'the commute', 'contracts', 'deposits', 'nightlife']

/** Types a word, waits, deletes it, moves to the next one. Shows the whole word while paused. */
function useTypedWord(playing: boolean) {
  const [step, setStep] = useState({ i: 0, length: WORDS[0].length, deleting: false })
  useEffect(() => {
    if (!playing) return
    const { i, length, deleting } = step
    let next = { i, length: length - 1, deleting: true }
    let wait = deleting ? 35 : 1600
    if (!deleting && length < WORDS[i].length) {
      next = { i, length: length + 1, deleting: false }
      wait = 70
    } else if (length === 0) {
      next = { i: (i + 1) % WORDS.length, length: 0, deleting: false }
      wait = 200
    }
    const timer = setTimeout(() => setStep(next), wait)
    return () => clearTimeout(timer)
  }, [playing, step])
  return playing ? WORDS[step.i].slice(0, step.length) : WORDS[step.i]
}

type Props = {
  box: RefObject<HTMLInputElement | null>
  question: string
  onType: (text: string) => void
  onAsk: () => void
}

export function Hero({ box, question, onType, onAsk }: Props) {
  const [playing, setPlaying] = useState(() => !matchMedia('(prefers-reduced-motion: reduce)').matches)
  const video = useRef<HTMLVideoElement>(null)
  const word = useTypedWord(playing)
  const me = useMe()

  useEffect(() => {
    if (playing) video.current?.play().catch(() => {}) // a browser may block it: the poster stays
    else video.current?.pause()
  }, [playing])

  return (
    <section className="hero">
      <video ref={video} muted loop playsInline aria-hidden="true" tabIndex={-1} poster="/hero.jpg">
        <source src="/hero-phone.mp4" type="video/mp4" media="(max-width: 640px)" />
        <source src="/hero.mp4" type="video/mp4" />
      </video>
      <div className="shade" aria-hidden="true" />

      <header>
        <a href="/" className="brand">
          <img src="/logo.png" alt="" width="36" height="37" />
          know your corner
        </a>
        {me?.name && <Link to="/chat" className="enter">Open chat</Link>}
        {me?.login && !me.name && <a href="/api/auth/login" className="enter">Log in</a>}
      </header>

      <div className="hero-text">
        <h1 aria-label="Ask about living in Lisbon">
          <span aria-hidden="true">Ask about</span>
          <span aria-hidden="true" className="typed">
            {word}
            <span className="caret" />
          </span>
        </h1>
        <p>A personal chat guide for students moving to Lisbon.</p>
        <form className="ask" onSubmit={(e) => { e.preventDefault(); onAsk() }}>
          <input
            ref={box}
            value={question}
            onChange={(e) => onType(e.target.value)}
            maxLength={4000}
            aria-label="Your question"
            autoComplete="off"
            placeholder="Where to live for €500?"
          />
          <button aria-label="Ask">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M12 19V5M5 12l7-7 7 7" />
            </svg>
          </button>
        </form>
      </div>

      <button type="button" className="pause" onClick={() => setPlaying(!playing)}>
        {playing ? 'Pause' : 'Play'}
      </button>
    </section>
  )
}
