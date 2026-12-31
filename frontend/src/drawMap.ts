import { LngLatBounds, Map, Marker, NavigationControl, setWorkerUrl, type StyleSpecification } from 'maplibre-gl'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url'
import 'maplibre-gl/dist/maplibre-gl.css'
import { isPlace, type Place } from './api'

setWorkerUrl(workerUrl)

// OpenFreeMap's light style in this site's colors: blue river, green parks, white roads.
const STYLE = 'https://tiles.openfreemap.org/styles/positron'
const LAND = '#f1f1ef'
const COLORS: Record<string, string> = {
  background: LAND,
  landuse_residential: LAND,
  building: '#e9e9e6',
  water: '#a9d4f7',
  waterway: '#a9d4f7',
  park: '#cbe6c1',
  landcover_wood: '#cbe6c1',
}

async function loadStyle(): Promise<StyleSpecification> {
  const response = await fetch(STYLE)
  if (!response.ok) throw new Error('The map style did not load')
  const style: StyleSpecification = await response.json()
  // Road outlines and small place names make it busy. The pins already name the places.
  style.layers = style.layers.filter((layer) => !/casing|label_other/.test(layer.id))
  for (const layer of style.layers) {
    const color = COLORS[layer.id] ?? (layer.id.startsWith('highway_') ? '#ffffff' : undefined)
    if (color) layer.paint = { ...layer.paint, [`${layer.type}-color`]: color }
  }
  return style
}

type Pin = { place: Place; element: HTMLElement; label: HTMLElement }

function makePin(place: Place): Pin {
  const element = document.createElement('div')
  element.className = `pin ${place.kind}`
  const label = document.createElement('b')
  // "Caparica (Monte and Costa da Caparica)" and "Anjos / Intendente" are too long for a small map.
  label.textContent = place.kind === 'campus' ? 'Campus' : place.name.split(/ [/(]/)[0]
  element.append(document.createElement('i'), label)
  return { place, element, label }
}

type Box = [left: number, top: number, right: number, bottom: number]
const overlap = (a: Box, b: Box) =>
  Math.max(0, Math.min(a[2], b[2]) - Math.max(a[0], b[0])) * Math.max(0, Math.min(a[3], b[3]) - Math.max(a[1], b[1]))

/** Puts each label left or right of its pin: tries every combination and keeps the one that covers the least. */
function placeLabels(map: Map, pins: Pin[]) {
  const spots = pins.map(({ place, label }) => {
    const { x, y } = map.project([place.lon, place.lat])
    return { x, y, width: label.offsetWidth, half: label.offsetHeight / 2 }
  })
  const dots = spots.map(({ x, y }): Box => [x - 10, y - 10, x + 10, y + 10])
  let best = { cost: Infinity, combination: 0 }
  for (let combination = 0; combination < 2 ** pins.length; combination++) {
    const labels = spots.map(({ x, y, width, half }, i): Box =>
      (combination >> i) & 1 ? [x - 15 - width, y - half, x - 15, y + half] : [x + 15, y - half, x + 15 + width, y + half])
    let cost = 0
    labels.forEach((label, i) => {
      const others = [...labels.slice(i + 1), ...dots.filter((_, j) => j !== i)]
      cost += others.reduce((sum, other) => sum + overlap(label, other), 0)
      cost += 32 * (Math.max(0, -label[0]) + Math.max(0, label[2] - map.getContainer().clientWidth))
    })
    if (cost < best.cost) best = { cost, combination }
  }
  pins.forEach((pin, i) => pin.element.classList.toggle('left', Boolean((best.combination >> i) & 1)))
}

export async function drawMap(container: HTMLElement, places: Place[]) {
  const style = await loadStyle()
  const map = new Map({
    container,
    style,
    cooperativeGestures: true, // scrolling the chat doesn't zoom the map by accident
    attributionControl: { compact: false },
    dragRotate: false,
    pitchWithRotate: false,
  })
  map.touchZoomRotate.disableRotation()
  map.addControl(new NavigationControl({ showCompass: false }), 'top-right')

  const pins = places.map(makePin)
  const bounds = new LngLatBounds()
  for (const pin of pins) {
    bounds.extend([pin.place.lon, pin.place.lat])
    new Marker({ element: pin.element }).setLngLat([pin.place.lon, pin.place.lat]).addTo(map)
  }
  function showAll() {
    const side = Math.min(container.clientWidth * 0.35, 30 + Math.max(...pins.map((pin) => pin.label.offsetWidth)))
    map.fitBounds(bounds, { padding: { top: 50, bottom: 60, left: side, right: side }, maxZoom: 14, animate: false })
    placeLabels(map, pins)
  }
  showAll()
  map.on('resize', showAll) // such as a phone turned on its side
  map.on('zoomend', () => placeLabels(map, pins))

  return {
    remove: () => map.remove(),
    highlight: (name?: string) =>
      pins.forEach((pin) => pin.element.classList.toggle('hot', name !== undefined && isPlace(pin.place, name))),
  }
}
