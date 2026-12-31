const PATHS = {
  plus: 'M12 5v14M5 12h14',
  send: 'M12 19V5M5 12l7-7 7 7',
  menu: 'M4 8h16M4 16h16',
  more: 'M5 12h.01M12 12h.01M19 12h.01',
  save: 'M6 4h12v16l-6-4.5L6 20z',
  close: 'M6 6l12 12M18 6L6 18',
}

export function Icon({ name, size = 20, width = 2.2 }: { name: keyof typeof PATHS; size?: number; width?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={width} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={PATHS[name]} />
    </svg>
  )
}
