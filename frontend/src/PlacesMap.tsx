import { useEffect, useRef, useState } from 'react'
import type { Place } from './api'
import type { drawMap } from './drawMap'

/** A map of the places in one answer. `hot` is the place the reader points at. */
export function PlacesMap({ places, hot }: { places: Place[]; hot?: string }) {
  const box = useRef<HTMLDivElement>(null)
  const [failed, setFailed] = useState(false)
  const [map, setMap] = useState<Awaited<ReturnType<typeof drawMap>>>()

  // A browser can only keep a few maps alive, so each one is drawn when it scrolls near and removed when it leaves.
  useEffect(() => {
    let near = false
    let drawn: typeof map
    const watcher = new IntersectionObserver(async ([entry]) => {
      if (entry.isIntersecting === near) return
      near = entry.isIntersecting
      if (!near) {
        drawn?.remove()
        drawn = undefined
        return setMap(undefined)
      }
      try {
        const { drawMap } = await import('./drawMap')
        if (!near || !box.current) return
        const made = await drawMap(box.current, places)
        if (!near || drawn) return made.remove()
        setMap((drawn = made))
      } catch {
        setFailed(true) // the answer still names every place, so the page just leaves the map out
      }
    }, { rootMargin: '400px' })
    watcher.observe(box.current!)
    return () => {
      near = false
      watcher.disconnect()
      drawn?.remove()
    }
  }, [places])

  useEffect(() => map?.highlight(hot), [map, hot])

  if (failed) return null
  return <div ref={box} className="map" role="region" aria-label={`Map of ${places.map((p) => p.name).join(', ')}`} />
}
