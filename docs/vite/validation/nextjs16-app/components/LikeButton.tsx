'use client'

import { useState } from 'react'

export function LikeButton({ bookTitle }: { bookTitle: string }) {
  const [likes, setLikes] = useState(0)

  return (
    <button
      type="button"
      data-testid="like-button"
      aria-label={`Like ${bookTitle} on ${process.env.NEXT_PUBLIC_APP_NAME}`}
      onClick={() => setLikes((n) => n + 1)}
    >
      ♥ Like ({likes})
    </button>
  )
}
