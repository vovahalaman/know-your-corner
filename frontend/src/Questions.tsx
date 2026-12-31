import { useRef, useState } from 'react'

const QUESTIONS = [
  {
    title: 'Where should I live?',
    answer: 'Anjos',
    detail: 'If you study at Técnico and can pay €500. It’s 20 minutes away, and rooms cost €365–500.',
    ask: 'I study at Técnico and can pay €500 a month. Where should I live?',
  },
  {
    title: 'What will a month cost?',
    answer: '€570–765',
    detail: 'In Arroios, with the room, bills and a transport pass. Food is extra.',
    ask: 'What will a month in Arroios cost me?',
  },
  {
    title: 'Is my contract legal?',
    answer: 'Clause 5 isn’t',
    detail: 'It asks for a three-month deposit. The law allows two. Attach your PDF, even in Portuguese.',
    ask: 'Is anything in my contract illegal?',
  },
  {
    title: 'Is this a scam?',
    answer: 'Don’t pay yet',
    detail: 'If they want a deposit before you can visit, that’s a known warning sign.',
    ask: 'The landlord wants a deposit before I can see the room. Is that normal?',
  },
]

export function Questions({ onAsk }: { onAsk: (question: string) => void }) {
  const [open, setOpen] = useState(0)
  const timer = useRef<number>(undefined)

  function pick(i: number, button: HTMLElement) {
    clearTimeout(timer.current)
    setOpen(i)
    // On a phone the answer above folds up, which can pull the tapped question off the screen.
    setTimeout(() => {
      if (button.getBoundingClientRect().top < 0) button.scrollIntoView()
    }, 460)
  }

  // The short wait keeps the answer when the mouse only crosses a question on its way to the card.
  function hover(i: number) {
    clearTimeout(timer.current)
    if (matchMedia('(hover: hover) and (min-width: 1000px)').matches) {
      timer.current = window.setTimeout(() => setOpen(i), 90)
    }
  }

  return (
    <section className="questions">
      <h2>Ask before you move</h2>
      <div className="stage">
        <div className="shell" aria-hidden="true" />
        <ul>
          {QUESTIONS.map((q, i) => (
            <li key={q.title} className={i === open ? 'on' : undefined}>
              <h3>
                <button
                  type="button"
                  className="pick"
                  aria-expanded={i === open}
                  aria-controls={`answer-${i}`}
                  onClick={(e) => pick(i, e.currentTarget)}
                  onMouseEnter={() => hover(i)}
                  onMouseLeave={() => clearTimeout(timer.current)}
                >
                  {q.title}
                </button>
              </h3>
              <div id={`answer-${i}`} className="answer">
                <div className="clip">
                  <div className="card">
                    <p className="card-title">{q.answer}</p>
                    <p className="card-detail">{q.detail}</p>
                    <button type="button" className="pill" onClick={() => onAsk(q.ask)}>
                      Ask this question
                    </button>
                  </div>
                </div>
              </div>
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}
