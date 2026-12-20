import { useState, type FormEvent } from 'react'
import { useParams } from 'react-router'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { addReview, fetchBook } from '../lib/api.ts'

function LikeButton() {
  const [likes, setLikes] = useState(0)
  return (
    <button type="button" data-testid="like" onClick={() => setLikes((n) => n + 1)}>
      ♥ Like ({likes})
    </button>
  )
}

export function BookDetail() {
  const { id = '' } = useParams()
  const qc = useQueryClient()
  const { data, isPending, error } = useQuery({ queryKey: ['book', id], queryFn: () => fetchBook(id) })
  const mutation = useMutation({
    mutationFn: (v: { author: string; text: string; rating: number }) => addReview(id, v),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['book', id] }),
  })

  if (isPending) return <p>Loading…</p>
  if (error) return <p role="alert">Not found ({error.message})</p>
  const { book, reviews } = data

  function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = e.currentTarget
    const f = new FormData(form)
    mutation.mutate(
      { author: String(f.get('author')), text: String(f.get('text')), rating: Number(f.get('rating')) },
      { onSuccess: () => form.reset() },
    )
  }

  return (
    <article>
      <h2 data-testid="book-title">{book.title}</h2>
      <p>{book.author} · {book.year} · ★ {book.rating.toFixed(1)}</p>
      <p>{book.summary}</p>
      <LikeButton />
      <h3>Reviews ({reviews.length})</h3>
      <ul data-testid="reviews">
        {reviews.map((r) => (
          <li key={r.id}><strong>{r.author}</strong> ({r.rating}/5): {r.text}</li>
        ))}
      </ul>
      <form onSubmit={onSubmit} data-testid="review-form">
        <input name="author" placeholder="Your name" required />
        <input name="rating" type="number" min={1} max={5} defaultValue={5} />
        <input name="text" placeholder="Your review" required />
        <button type="submit" disabled={mutation.isPending}>Add review</button>
      </form>
    </article>
  )
}
