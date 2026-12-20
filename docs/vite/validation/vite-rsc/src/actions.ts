'use server'

import { addReview as save } from './books.ts'

// Server Function: the browser only receives a reference (id + export name); the body stays in the rsc environment.
// It is used as <form action={addReview.bind(null, bookId)}> so it also works before hydration (progressive enhancement).
export async function addReview(bookId: number, formData: FormData) {
  const author = String(formData.get('author') ?? '').trim()
  const text = String(formData.get('text') ?? '').trim()
  const rating = Number(formData.get('rating') ?? 5)
  if (!author || !text) return
  save(bookId, { author, text, rating: Math.min(5, Math.max(1, rating || 5)) })
}
