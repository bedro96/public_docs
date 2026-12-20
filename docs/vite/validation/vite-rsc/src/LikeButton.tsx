'use client'

import { useState } from 'react'

// Client Component: the only code from this app that is hydrated in the browser.
export function LikeButton() {
  const [likes, setLikes] = useState(0)
  return (
    <button data-testid="like" onClick={() => setLikes((n) => n + 1)}>
      ♥ Like{likes ? ` (${likes})` : ''}
    </button>
  )
}
