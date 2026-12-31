import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { logOut } from './api'
import { Conversation } from './Conversation'
import { Icon } from './Icon'
import { useMe } from './useMe'
import './chat.css'

function Brand() {
  return (
    <Link to="/" className="brand">
      <img src="/logo.png" alt="" width="36" height="37" />
      know your corner
    </Link>
  )
}

export function Chat() {
  const [chat, setChat] = useState(0) // a new number gives a new, empty conversation
  const [menu, setMenu] = useState(false) // on small screens the sidebar opens as a menu
  const me = useMe()
  const [search] = useSearchParams()
  const menuButton = useRef<HTMLButtonElement>(null)

  function newChat() {
    setChat(chat + 1)
    setMenu(false)
  }

  useEffect(() => {
    if (!menu) return
    const close = () => setMenu(false)
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && close()
    const wide = matchMedia('(min-width: 901px)')
    wide.addEventListener('change', close)
    addEventListener('keydown', onKey)
    return () => {
      wide.removeEventListener('change', close)
      removeEventListener('keydown', onKey)
      menuButton.current?.focus()
    }
  }, [menu])

  return (
    <div className={menu ? 'chat open' : 'chat'}>
      <aside aria-label="Chats">
        <div className="side-top">
          <Brand />
          <button type="button" className="icon close" aria-label="Close menu" onClick={() => setMenu(false)}>
            <Icon name="close" size={22} />
          </button>
        </div>
        <button type="button" className="new" onClick={newChat}>
          <Icon name="plus" />
          New chat
        </button>
        <div className="account">
          {me?.name && (
            <>
              <span className="name" title={me.name}>{me.name}</span>
              <button type="button" onClick={logOut}>Log out</button>
            </>
          )}
          {me?.login && !me.name && <a href="/api/auth/login" className="new">Log in with Google</a>}
        </div>
      </aside>
      <div className="veil" onClick={() => setMenu(false)} />

      <main inert={menu}>
        <div className="bar">
          <button ref={menuButton} type="button" className="icon" aria-label="Open menu" aria-expanded={menu} onClick={() => setMenu(true)}>
            <Icon name="menu" size={24} />
          </button>
          <Brand />
          <button type="button" className="icon" aria-label="New chat" onClick={newChat}>
            <Icon name="plus" />
          </button>
        </div>
        {search.get('login') === 'failed' && me && !me.name && (
          <p className="notice" role="alert">Login didn’t work. <a href="/api/auth/login">Try again</a></p>
        )}
        <Conversation key={chat} />
      </main>
    </div>
  )
}
