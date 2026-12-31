import { Link } from 'react-router'

export function Brand() {
  return (
    <Link to="/" className="brand">
      <img src="/logo.png" alt="" width="36" height="37" />
      know your corner
    </Link>
  )
}
