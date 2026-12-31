import { Link } from 'react-router'
import { Brand } from './Brand'
import { Contact } from './Legal'

export function Footer() {
  return (
    <footer>
      <div className="foot">
        <div className="foot-about">
          <Brand />
          <p>An AI guide for students moving to Lisbon. A student project at NOVA IMS.</p>
        </div>
        <nav aria-label="Footer">
          <ul>
            <li><Link to="/chat">Open chat</Link></li>
            <li><Link to="/privacy">Privacy</Link></li>
            <li><Link to="/terms">Terms</Link></li>
          </ul>
        </nav>
        <div>
          <h2>Contact</h2>
          <p><Contact /></p>
        </div>
        <div>
          <h2>Data from</h2>
          <p><a href="https://transitous.org/sources/">Transitous</a> (journey times)</p>
          <p><a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a> (maps)</p>
        </div>
        <p className="foot-end">
          © 2026 Volodymyr Khalaman, Martin Rodriguez and Nick Hülsmeyer. Contract checks are not legal advice.
        </p>
      </div>
    </footer>
  )
}
