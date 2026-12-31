import { useState, type MouseEvent } from 'react'
import { Link } from 'react-router'
import { deleteChat, deleteData, logOut, type ChatTitle, type Me, type SavedPlace } from './api'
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
  const [erasing, setErasing] = useState(false) // asks before deleting all of this user's data
  const [problem, setProblem] = useState(false)

  // The menu opens above everything else on the page, so it has to be told where its button is.
  function placeMenu(e: MouseEvent<HTMLButtonElement>) {
    const button = e.currentTarget.getBoundingClientRect()
    const menu = e.currentTarget.nextElementSibling as HTMLElement
    const height = 44 * menu.childElementCount + 12
    menu.style.top = `${button.bottom + height < innerHeight ? button.bottom : button.top - height}px` // above it at the end of the page
    menu.style.right = `${innerWidth - button.right}px`
  }

  async function erase() {
    const done = await deleteData()
    setProblem(!done)
    if (done) location.assign('/') // a fresh page, so nothing of this user stays on the screen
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
          <span className="face" aria-hidden="true">
            {me.name[0]} {/* shows when there is no picture, or it doesn't load */}
            {me.picture && <img src={me.picture} alt="" referrerPolicy="no-referrer" onError={(e) => { e.currentTarget.hidden = true }} />}
          </span>
          <span className="name">{me.name}</span>
          <button type="button" className="icon" aria-label="Your account" popoverTarget="menu-account" onClick={placeMenu}>
            <Icon name="more" width={4.4} />
          </button>
          <div id="menu-account" popover="auto" className="menu">
            <a href="/api/account" download>Download my data</a>
            <button type="button" onClick={(e) => {
              e.currentTarget.parentElement!.hidePopover()
              setProblem(false)
              setErasing(true)
            }}>
              Delete my data
            </button>
            <button type="button" onClick={logOut}>Log out</button>
          </div>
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
      {erasing && (
        <Dialog
          title="Delete all your data?"
          text="Your chats, your saved places and what I remember about you will be deleted, and you’ll be logged out. This can’t be undone."
          onClose={() => setErasing(false)}
        >
          {problem && <p role="alert">Couldn’t delete it. Try again.</p>}
          <button type="button" className="chip" onClick={() => setErasing(false)}>Cancel</button>
          <button type="button" className="pill" onClick={erase}>Delete everything</button>
        </Dialog>
      )}
    </>
  )
}
