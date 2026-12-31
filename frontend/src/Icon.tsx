const PATHS = {
  plus: 'M12 5v14M5 12h14',
  send: 'M12 19V5M5 12l7-7 7 7',
  menu: 'M4 8h16M4 16h16',
  more: 'M5 12h.01M12 12h.01M19 12h.01',
  save: 'M6 4h12v16l-6-4.5L6 20z',
  clip: 'M20.5 11.5l-8.4 8.4a5.5 5.5 0 0 1-7.8-7.8l8.8-8.8a3.7 3.7 0 0 1 5.2 5.2l-8.8 8.8a1.8 1.8 0 0 1-2.6-2.6l8-8',
  close: 'M6 6l12 12M18 6L6 18',
}

export function Icon({ name, size = 20, width = 2.2 }: { name: keyof typeof PATHS; size?: number; width?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={width} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={PATHS[name]} />
    </svg>
  )
}
