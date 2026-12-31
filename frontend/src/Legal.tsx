import { useEffect, type ReactNode } from 'react'
import { Link } from 'react-router'
import { Brand } from './Brand'
import { Footer } from './Footer'

// The public address for questions about data. While it is empty, the app can't be put online (see Dockerfile).
const CONTACT = 'knowyourcorner.lisbon@gmail.com'

export const Contact = () =>
  CONTACT ? <a href={`mailto:${CONTACT}`}>{CONTACT}</a> : <mark>Add a contact address in Legal.tsx</mark>

function Page({ title, updated, children }: { title: string; updated: string; children: ReactNode }) {
  useEffect(() => {
    const before = document.title
    document.title = `${title} | ${before}`
    window.scrollTo(0, 0) // the link that opens this page is at the bottom of another one
    return () => { document.title = before }
  }, [title])
  return (
    <>
      <header className="legal-top">
        <Brand />
        <Link to="/chat" className="pill">Open chat</Link>
      </header>
      <main className="legal-page">
        <h1>{title}</h1>
        <p className="updated">Last changed on {updated}</p>
        {children}
      </main>
      <Footer />
    </>
  )
}

// The periods here are promises that the code keeps: db.py (KEEP, usage) and tracing.py (KEEP_DAYS). Change both together.
const KEPT = [
  ['Your chats, if you log in', 'So you can open them again.', 'MongoDB, Paris', '12 months after the last message'],
  ['Your saved places, and the campus, budget and lifestyle you told the guide, if you log in', 'So you don’t have to repeat them.', 'MongoDB, Paris', '12 months after your last question'],
  ['Every question and answer, also without login. If you log in, also your first name and the details you told the guide', 'Google’s AI model, Gemini, writes the answers and needs the conversation so far.', 'Google Cloud, EU', '7 days'],
  ['A log of every question and answer, with a random chat number. We don’t add your name, but the text can contain it, for example if you ask for it', 'To find mistakes and improve the answers.', 'Langfuse, Ireland', '14 days'],
  ['Your Google account number, name and picture address, if you log in', 'To recognise you. We don’t get your email address or password.', 'In a cookie on your device. The number is also stored with your chats.', '14 days after your last visit'],
  ['How many questions you asked today, with your account number, or with a random number and a scrambled form of your internet (IP) address', 'Every answer costs money, so there is a daily limit.', 'MongoDB, Paris', '2 days'],
  ['Server logs: IP address, browser, the page you opened and when', 'To keep the app safe and working.', 'Google Cloud', '30 days'],
]

export function Privacy() {
  return (
    <Page title="Privacy" updated="31 December 2026">
      <p className="lead">
        You can use the guide without an account. We don’t show ads, sell data or follow you around the web. This page
        says what we store, why, and how to delete it.
      </p>

      <h2>Who is responsible</h2>
      <p>
        Volodymyr Khalaman, Martin Rodriguez and Nick Hülsmeyer, students at NOVA IMS in Lisbon, are responsible together.
        Write to <Contact /> about anything on this page. You can also use your rights with each of us separately.
      </p>

      <h2>What we store, and for how long</h2>
      <table>
        <thead>
          <tr><th>What</th><th>Why</th><th>Where</th><th>Deleted after</th></tr>
        </thead>
        <tbody>
          {KEPT.map(([what, why, where, until]) => (
            <tr key={what}>
              <th scope="row">{what}</th>
              <td data-label="Why">{why}</td>
              <td data-label="Where">{where}</td>
              <td data-label="Deleted after">{until}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p>
        Old logs of questions and answers are deleted with the first question of a day. If nobody uses the app for a while,
        they go when someone does.
      </p>

      <h2>Your rental contract</h2>
      <p>
        We only read your PDF after you say yes. It goes to Google’s Gemini in the EU, and we don’t save the file. Black out
        names, ID numbers and addresses first if you can, also your landlord’s.
      </p>
      <p>
        The results, such as the rent, the dates and a summary of each clause, stay in the open page until you close or
        reload it. When you ask about them, they are also part of the conversation that Google keeps for 7 days. The guide’s
        answers about your contract are stored and logged like all other answers. You can change your mind at any time:
        close the page, and delete the chat if you were logged in.
      </p>

      <h2>Who else gets data</h2>
      <ul>
        <li>
          <b>Google Cloud</b> runs the app and the AI model. Google doesn’t train its models with your questions. See{' '}
          <a href="https://cloud.google.com/terms/cloud-privacy-notice">its privacy page</a>.
        </li>
        <li>
          <b>MongoDB</b> stores chats and saved places. See{' '}
          <a href="https://www.mongodb.com/legal/privacy/privacy-policy">its privacy page</a>.
        </li>
        <li>
          <b>Langfuse</b>, part of ClickHouse, stores the logs of questions and answers. See{' '}
          <a href="https://langfuse.com/privacy">its privacy page</a>.
        </li>
        <li>
          <b>Google</b> handles the login, if you use it, and your browser loads your profile picture from there. See{' '}
          <a href="https://policies.google.com/privacy">its privacy page</a>.
        </li>
        <li>
          <b>OpenFreeMap</b> sends the maps under answers from servers in Germany and Finland. It sees your IP address and
          which area you look at, but not your questions. See <a href="https://openfreemap.org/privacy/">its privacy page</a>.
        </li>
      </ul>
      <p>
        We picked storage in the EU wherever we could choose. Google, MongoDB and ClickHouse are American companies, so some data, such as
        server logs, can be handled outside the EU. Their contracts then include the EU’s standard contractual clauses,
        which require the same protection.
      </p>

      <h2>Why we are allowed to</h2>
      <ul>
        <li><b>To give you what you asked for</b> (GDPR article 6(1)(b)): answers, login, saved chats and places.</li>
        <li><b>Because you said yes</b> (article 6(1)(a)): reading your contract.</li>
        <li>
          <b>Because we have a good reason that doesn’t harm you</b> (“legitimate interest”, article 6(1)(f)): logs, maps and
          the daily limit. They keep the app safe, affordable and correct. You can object to this.
        </li>
      </ul>
      <p>
        You don’t have to give us any data, but without a question there is no answer. The guide only makes suggestions. It
        makes no decisions about you.
      </p>

      <h2>Your rights</h2>
      <ul>
        <li><b>Get a copy, or delete everything:</b> log in, open the chat, and use the menu next to your name.</li>
        <li><b>Delete one chat:</b> use the menu next to it. Its logs are deleted too.</li>
        <li>
          <b>Correct, limit or object:</b> write to <Contact />. If you weren’t logged in, tell us when you asked and what
          about, because we can’t see which questions are yours. We answer within a month.
        </li>
        <li>
          <b>Complain:</b> to the Portuguese data protection authority, <a href="https://www.cnpd.pt/">CNPD</a>, or the one in
          your own EU country.
        </li>
      </ul>
      <p>After you delete something, Google’s copy of the conversation disappears within 7 days.</p>

      <h2>Cookies</h2>
      <p>
        We use one cookie, called “session”. It keeps you logged in and counts the questions of visitors without an account.
        The app can’t work without it, so there is no cookie banner. There are no advertising or statistics cookies.
      </p>

      <h2>Please leave out</h2>
      <p>
        Don’t type things the guide doesn’t need, such as ID numbers, bank details, your health or other people’s data. The
        guide is only for people aged 18 and over, because Google’s rules for Gemini require that.
      </p>

      <h2>Changes</h2>
      <p>If we change what we store, we update this page and its date first.</p>
    </Page>
  )
}

export function Terms() {
  return (
    <Page title="Terms" updated="31 December 2026">
      <p className="lead">Know Your Corner is free. By using it you agree to these few rules.</p>

      <h2>What it is</h2>
      <p>
        A student project at NOVA IMS by Volodymyr Khalaman, Martin Rodriguez and Nick Hülsmeyer. It helps you compare
        neighborhoods in and around Lisbon and read a rental contract. We don’t rent out rooms, and nobody pays us to
        recommend a place. It is not an official service of the university.
      </p>

      <h2>You are talking to an AI</h2>
      <p>
        Google’s AI model, Gemini, writes the answers from data we collected. It can be wrong or out of date. Rents are typical
        asking prices, not offers. Check anything important before you pay or sign.
      </p>

      <h2>Not legal advice</h2>
      <p>
        The contract check compares some points of your contract with Portuguese law. It can miss problems and misread text. For
        advice, ask your university’s housing office or a lawyer.
      </p>

      <h2>Fair use</h2>
      <ul>
        <li>You must be 18 or older.</li>
        <li>There is a daily limit of questions, so that everyone gets a turn.</li>
        <li>Don’t try to break the app, get around its limits or see other people’s data.</li>
        <li>Only add contracts that you are allowed to share.</li>
      </ul>

      <h2>What you can expect</h2>
      <p>
        We do our best, but we can’t promise that the app is always online or always right, and we may change or stop it. What
        you type stays yours. Our <Link to="/privacy">privacy page</Link> says what happens with it.
      </p>
      <p>Portuguese law applies. Nothing here takes away rights that the law gives you.</p>

      <h2>Contact</h2>
      <p>Found a mistake? Write to <Contact />.</p>
    </Page>
  )
}
