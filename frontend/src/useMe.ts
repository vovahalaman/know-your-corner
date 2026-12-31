import { useEffect, useState } from 'react'
import { getMe, type Me } from './api'

/** Who is logged in. Undefined until Python has answered. */
export function useMe() {
  const [me, setMe] = useState<Me>()
  useEffect(() => {
    getMe().then((me) => setMe(me && { ...me, name: me.name && me.name.split(' ')[0] })) // only the first name
  }, [])
  return me
}
