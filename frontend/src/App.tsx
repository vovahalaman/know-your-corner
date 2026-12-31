import { useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import { Hero } from './Hero'
import { Questions } from './Questions'

export function App() {
  const [question, setQuestion] = useState('')
  const box = useRef<HTMLInputElement>(null)
  const navigate = useNavigate()

  function fillBox(text: string) {
    setQuestion(text)
    window.scrollTo({ top: 0 })
    box.current?.focus({ preventScroll: true })
  }

  function openChat() {
    navigate('/chat', { state: { question: question.trim() } })
  }

  return (
    <>
      <Hero box={box} question={question} onType={setQuestion} onAsk={openChat} />
      <Questions onAsk={fillBox} />

      <section className="closing">
        <p>Find your corner before you land.</p>
        <button type="button" className="pill" onClick={() => fillBox(question)}>
          Ask your first question
        </button>
      </section>

      <footer>
        <p>A student project at NOVA IMS. Contract checks are not legal advice.</p>
        <p>
          Journey times from <a href="https://transitous.org/sources/">Transitous</a>, map data ©{' '}
          <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>
        </p>
      </footer>
    </>
  )
}
