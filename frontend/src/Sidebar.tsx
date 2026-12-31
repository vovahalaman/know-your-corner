import { useState, type MouseEvent } from 'react'
import { Link } from 'react-router'
import { deleteChat, logOut, type ChatTitle, type Me, type SavedPlace } from './api'
import { Dialog } from './Dialog'
import { Icon } from './Icon'

type Props = {
  me?: Me
  chats?: ChatTitle[]
  places?: SavedPlace[]
  failed: boolean
  current: string
  onNew: (question?: string) => void
  onOpen: () => void
  onDeleted: (id: string) => void
}

export function Sidebar({ me, chats, places, failed, current, onNew, onOpen, onDeleted }: Props) {
  const [deleting, setDeleting] = useState<ChatTitle>()
  const [problem, setProblem] = useState(false)

  // The menu opens above everything else on the page, so it has to be told where its button is.
  function placeMenu(e: MouseEvent<HTMLButtonElement>) {
    const button = e.currentTarget.getBoundingClientRect()
    const menu = e.currentTarget.nextElementSibling as HTMLElement
    menu.style.top = `${Math.min(button.bottom, innerHeight - 64)}px`
    menu.style.left = `${button.right - 140}px`
  }

  async function remove(chat: ChatTitle) {
    const done = await deleteChat(chat.id)
    setProblem(!done)
    if (!done) return
    setDeleting(undefined)
    onDeleted(chat.id)
  }

  return (
    <>
      <button type="button" className="new" onClick={() => onNew()}>
        <Icon name="plus" />
        New chat
      </button>

      {me?.name && (
        <>
          {failed && <p className="none" role="alert">Couldn’t load your chats and places.</p>}
          {chats && chats.length > 0 && (
            <>
              <h2 id="recents">Recents</h2>
              <ul className="rows recents" aria-labelledby="recents">
                {chats.map((chat) => (
                  <li key={chat.id} className="row">
                    <Link to={`/chat/${chat.id}`} aria-current={chat.id === current ? 'page' : undefined} onClick={onOpen}>{chat.title}</Link>
                    <button type="button" className="icon more" aria-label={`Options for ${chat.title}`} popoverTarget={`menu-${chat.id}`} onClick={placeMenu}>
                      <Icon name="more" width={4.4} />
                    </button>
                    <div id={`menu-${chat.id}`} popover="auto" className="menu">
                      <button type="button" onClick={(e) => {
                        e.currentTarget.parentElement!.hidePopover() // first, so the dialog gives the keyboard back to the ··· button
                        setProblem(false)
                        setDeleting(chat)
                      }}>
                        Delete
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            </>
          )}
          {places && (
            <>
              <h2 id="places">Saved places</h2>
              {places.length === 0 && <p className="none hint">Save a place and it shows up here.</p>}
              <ul className="rows" aria-labelledby="places">
                {places.map(({ name, rent }) => (
                  <li key={name} className="row">
                    <button type="button" onClick={() => onNew(`Tell me about living in ${name}.`)}>{name}</button>
                    {rent && <span>€{rent.min}–{rent.max}</span>}
                  </li>
                ))}
              </ul>
            </>
          )}
        </>
      )}

      {me?.name && (
        <div className="account">
          <span className="name" title={me.name}>{me.name}</span>
          <button type="button" onClick={logOut}>Log out</button>
        </div>
      )}
      {me?.login && !me.name && (
        <div className="account guest">
          <p>Log in to save your chats and places.</p>
          <a href="/api/auth/login" className="new">Log in with Google</a>
        </div>
      )}

      {deleting && (
        <Dialog title="Delete chat?" text={`“${deleting.title}” will be deleted. This can’t be undone.`} onClose={() => setDeleting(undefined)}>
          {problem && <p role="alert">Couldn’t delete it. Try again.</p>}
          <button type="button" className="chip" onClick={() => setDeleting(undefined)}>Cancel</button>
          <button type="button" className="pill" onClick={() => remove(deleting)}>Delete</button>
        </Dialog>
      )}
    </>
  )
}
