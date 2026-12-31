import Markdown from 'react-markdown'

type Block = { kind: 'text' | 'sources'; text: string } | { kind: 'place'; name: string; facts: string[]; text: string }

/** Finds the places in an answer. The agent writes each as "**Name** · rent · minutes" with a few words below. */
export function toBlocks(answer: string): Block[] {
  const blocks: Block[] = []
  let open = false // the last block still takes the next line
  for (const line of answer.split('\n')) {
    const bold = line.match(/^\s*(?:[-*]\s+|\d+\.\s+)?\*\*(.+?)\*\*(.*)$/)
    const [name, ...facts] = bold ? (bold[1] + bold[2]).split('·').map((part) => part.trim()) : []
    const last = blocks.at(-1)
    if (name && facts.length) {
      blocks.push({ kind: 'place', name, facts, text: '' })
      open = true
    } else if (/^sources?:/i.test(line)) {
      blocks.push({ kind: 'sources', text: line })
      open = false
    } else if (last?.kind === 'place' && !line.trim()) {
      open = false // an empty line ends a place
    } else if (last && open) {
      last.text += '\n' + line
    } else {
      blocks.push({ kind: 'text', text: line })
      open = true
    }
  }
  return blocks
}

function Formatted({ text }: { text: string }) {
  return (
    <Markdown components={{ a: ({ href, children }) => <a href={href} target="_blank" rel="noreferrer">{children}</a> }}>
      {text}
    </Markdown>
  )
}

export function AnswerText({ text }: { text: string }) {
  const shown = text.replace(/\*\*([^*\n]*)$/, '$1') // while it's being written, a bold name may not be closed yet
  return toBlocks(shown).map((block, i) =>
    block.kind === 'place' ? (
      <section key={i} className="place">
        <div className="place-head">
          <h3>{block.name}</h3>
          <p className="facts">{block.facts.map((fact) => <span key={fact}>{fact}</span>)}</p>
        </div>
        <Formatted text={block.text} />
      </section>
    ) : (
      <div key={i} className={block.kind}>
        <Formatted text={block.text} />
      </div>
    ),
  )
}
