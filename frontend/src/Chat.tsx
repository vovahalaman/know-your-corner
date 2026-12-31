import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router'
import { listChats, listPlaces, savePlace, type ChatTitle, type SavedPlace } from './api'
import { Conversation } from './Conversation'
import { Dialog } from './Dialog'
import { Icon } from './Icon'
import { Sidebar } from './Sidebar'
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
  const [menu, setMenu] = useState(false) // on small screens the sidebar opens as a menu
  const me = useMe()
  const [chats, setChats] = useState<ChatTitle[]>()
  const [places, setPlaces] = useState<SavedPlace[]>()
  const [failed, setFailed] = useState(false)
  const [askLogin, setAskLogin] = useState(false)
  const [search] = useSearchParams()
  const [notice, setNotice] = useState(search.get('login') === 'failed' ? 'Login didn’t work. Please try again.' : '')
  const menuButton = useRef<HTMLButtonElement>(null)

  // /chat/<id> is a saved chat. A new one gets its id here, and its address once its first answer is saved.
  const { id: savedId } = useParams()
  const location = useLocation()
  const navigate = useNavigate()
  const [firstId] = useState(() => crypto.randomUUID())
  const chatId: string = savedId ?? location.state?.id ?? firstId

  function newChat(question?: string) {
    navigate('/chat', { state: { id: crypto.randomUUID(), question } })
    setMenu(false)
    setNotice('')
  }

  const user = me?.name
  const refresh = useCallback(async () => {
    if (!user) return
    const [newChats, newPlaces] = await Promise.all([listChats(), listPlaces()])
    if (newChats) setChats(newChats)
    if (newPlaces) setPlaces(newPlaces)
    setFailed(!newChats || !newPlaces)
  }, [user])
  useEffect(() => { refresh() }, [refresh])

  async function toggleSaved(name: string) {
    if (!user) return setAskLogin(true)
    const list = await savePlace(name, !places?.some((p) => p.name === name))
    if (list) setPlaces(list)
    setNotice(list ? '' : 'Couldn’t update your saved places. Please try again.')
  }

  useEffect(() => {
    if (!menu) return
    const close = () => setMenu(false)
    // Escape closes only what is on top
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && !document.querySelector('dialog[open], :popover-open') && close()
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
        <Sidebar
          me={me}
          chats={chats}
          places={places}
          failed={failed}
          current={chatId}
          onNew={newChat}
          onOpen={() => { setMenu(false); setNotice('') }}
          onDeleted={(id) => { refresh(); if (id === chatId) newChat() }}
        />
      </aside>
      <div className="veil" onClick={() => setMenu(false)} />

      <main inert={menu}>
        <div className="bar">
          <button ref={menuButton} type="button" className="icon" aria-label="Open menu" aria-expanded={menu} onClick={() => setMenu(true)}>
            <Icon name="menu" size={24} />
          </button>
          <Brand />
          <button type="button" className="icon" aria-label="New chat" onClick={() => newChat()}>
            <Icon name="plus" />
          </button>
        </div>
        {notice && <p className="notice" role="alert">{notice}</p>}
        <Conversation
          key={chatId}
          chatId={chatId}
          saved={savedId !== undefined}
          name={user?.split(' ')[0]}
          onAnswer={refresh}
          isSaved={(place) => places?.some((p) => p.name === place.name) ?? false}
          onSave={me?.login ? toggleSaved : undefined}
        />
      </main>

      {askLogin && (
        <Dialog title="Log in to save places" text="Logging in starts a new chat, because this one isn’t saved." onClose={() => setAskLogin(false)}>
          <button type="button" className="chip" onClick={() => setAskLogin(false)}>Not now</button>
          <a href="/api/auth/login" className="pill">Log in with Google</a>
        </Dialog>
      )}
    </div>
  )
}
