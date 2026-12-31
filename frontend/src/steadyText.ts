const SPEED = 240 // letters per second, faster when a lot is waiting

/** The agent's words arrive in uneven pieces. This passes them on at a steady speed, in whole words. */
export function steadyText(show: (text: string) => void) {
  const atOnce = matchMedia('(prefers-reduced-motion: reduce)').matches
  let text = ''
  let shown = 0
  let last = 0
  let frame = 0
  let finished: (() => void) | undefined

  function step(now: number) {
    const waiting = text.length - shown
    shown = atOnce ? text.length : Math.min(text.length, shown + (Math.max(SPEED, waiting / 2.5) * (now - last)) / 1000)
    last = now
    const all = shown === text.length
    show(all && finished ? text : text.slice(0, shown).replace(/\S+$/, ''))
    frame = all ? 0 : requestAnimationFrame(step)
    if (all) finished?.()
  }

  function write(soFar: string) {
    text = soFar
    if (frame) return
    last = performance.now()
    frame = requestAnimationFrame(step)
  }

  return {
    write,
    /** Resolves when the last word is on the screen. */
    finish: (whole: string) => new Promise<void>((resolve) => { finished = resolve; write(whole) }),
    stop() {
      cancelAnimationFrame(frame)
      text = ''
      shown = frame = 0
    },
  }
}
