import { useEffect, useState } from 'react'
import { getMe, type Me } from './api'

/** Who is logged in. Undefined until Python has answered. */
export function useMe() {
  const [me, setMe] = useState<Me>()
  useEffect(() => {
    getMe().then(setMe)
  }, [])
  return me
}
