import type { Root, RootContent } from 'hast'
import type { ReactNode } from 'react'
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

/** Puts every word in its own <span>, so that each new one can fade in. */
function splitWords() {
  return function split(node: { children: RootContent[] }) {
    node.children = node.children.flatMap((child): RootContent[] => {
      if (child.type !== 'text') {
        if ('children' in child) split(child)
        return [child]
      }
      return child.value.split(/(\s+)/).map((part) =>
        part.trim()
          ? { type: 'element', tagName: 'span', properties: { className: ['word'] }, children: [{ type: 'text', value: part }] }
          : { type: 'text', value: part },
      )
    })
  } as (tree: Root) => void
}

// Not ready to show yet: a bold name without its end, or a place's first line that is still being written.
const UNFINISHED = /(?:^|\n)\s*(?:[-*]\s+|\d+\.\s+)?\*\*[^*\n]*\*\*\s*(?:·[^\n]*)?$|\*\*[^*\n]*$/

function Formatted({ text }: { text: string }) {
  return (
    <Markdown rehypePlugins={[splitWords]} components={{ a: ({ href, children }) => <a href={href} target="_blank" rel="noreferrer">{children}</a> }}>
      {text}
    </Markdown>
  )
}

type Props = { text: string; writing: boolean; onPoint: (place?: string) => void; bookmark: (place: string) => ReactNode }

export function AnswerText({ text, writing, onPoint, bookmark }: Props) {
  return toBlocks(writing ? text.replace(UNFINISHED, '') : text).map((block, i) =>
    block.kind === 'place' ? (
      <section key={i} className="place" onMouseEnter={() => onPoint(block.name)} onMouseLeave={() => onPoint()}>
        <div className="place-head">
          <h3>{block.name}</h3>
          <p className="facts">{block.facts.map((fact) => <span key={fact}>{fact}</span>)}</p>
        </div>
        <Formatted text={block.text} />
        {bookmark(block.name)}
      </section>
    ) : (
      <div key={i} className={block.kind}>
        <Formatted text={block.text} />
      </div>
    ),
  )
}
