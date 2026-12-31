import { useLayoutEffect, useRef, type ReactNode } from 'react'

type Props = { title: string; text: string; onClose: () => void; children: ReactNode }

/** The browser's own dialog: it keeps the keyboard inside, and Escape closes it. */
export function Dialog({ title, text, onClose, children }: Props) {
  const box = useRef<HTMLDialogElement>(null)
  // Not useEffect: that closes the dialog after it left the page, and then the keyboard loses its place.
  useLayoutEffect(() => {
    const dialog = box.current!
    dialog.showModal()
    return () => dialog.close()
  }, [])
  return (
    <dialog ref={box} aria-labelledby="dialog-title" onCancel={(e) => { e.preventDefault(); onClose() }}>
      <h2 id="dialog-title">{title}</h2>
      <p>{text}</p>
      <div className="choices">{children}</div>
    </dialog>
  )
}
