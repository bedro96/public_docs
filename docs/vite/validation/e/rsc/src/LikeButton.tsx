'use client'

import { useState } from 'react'

export function LikeButton() {
  const [n, setN] = useState(0)
  return <button onClick={() => setN(n + 1)}>Like ({n})</button>
}
