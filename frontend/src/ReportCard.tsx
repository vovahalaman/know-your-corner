import type { Finding, Report } from './api'

const GROUPS = [
  ['over_limit', 'Goes over a legal limit'],
  ['ask', 'Ask your landlord'],
  ['ai_spotted', 'Spotted by AI: read these yourself'],
] as const

function Findings({ items }: { items: Finding[] }) {
  return (
    <ul role="list"> {/* Safari hides a list without its own bullets from screen readers */}
      {items.map((item) => (
        <li key={item.text}>
          {item.text}
          {item.action && <p>{item.action}</p>}
          {item.source && <small>{item.source}</small>}
        </li>
      ))}
    </ul>
  )
}

/** What Python found in the contract. The words come from Python, not from the AI. */
export function ReportCard({ report }: { report: Report }) {
  const groups = GROUPS.filter(([key]) => report[key].length > 0)
  const facts = Object.entries(report.facts)
  const unchecked = report.unchecked.length
  return (
    <section className="report" aria-label="Contract report">
      {facts.length > 0 && (
        <dl>
          {facts.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
        </dl>
      )}
      {groups.map(([key, title]) => (
        <div key={key} className="group" data-kind={key}>
          <h3>{title}</h3>
          <Findings items={report[key]} />
        </div>
      ))}
      {groups.length === 0 && (
        <p className="group">{unchecked ? 'Nothing found in the parts I could check.' : 'Nothing over the legal limits I check, and nothing to ask about.'}</p>
      )}
      {unchecked > 0 && (
        <details>
          <summary>{unchecked === 1 ? '1 thing' : `${unchecked} things`} I couldn’t check</summary>
          <ul>{report.unchecked.map((name) => <li key={name}>{name}</li>)}</ul>
        </details>
      )}
      <p className="legal">
        Limits checked on {report.checked_on}. There may be reading mistakes, so compare this with your contract. It’s
        general information, not legal advice: for advice, ask your university’s housing office or a lawyer.
      </p>
    </section>
  )
}
