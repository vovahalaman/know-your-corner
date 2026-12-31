import { useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import { Footer } from './Footer'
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
        <button type="button" className="pill" onClick={openChat}>
          Ask your first question
        </button>
      </section>

      <Footer />
    </>
  )
}
