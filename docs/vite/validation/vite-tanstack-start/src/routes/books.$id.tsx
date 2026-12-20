import { createFileRoute, notFound, useRouter } from '@tanstack/react-router'
import { useState } from 'react'
import { fetchBook, postReview } from '~/server/fns'

export const Route = createFileRoute('/books/$id')({
  loader: async ({ params }) => {
    const data = await fetchBook({ data: Number(params.id) })
    if (!data) throw notFound()
    return data
  },
  notFoundComponent: () => <h2 data-testid="not-found">Book not found</h2>,
  component: BookDetail,
})

function LikeButton() {
  const [likes, setLikes] = useState(0)
  return (
    <button type="button" data-testid="like" onClick={() => setLikes((n) => n + 1)}>
      ♥ Like ({likes})
    </button>
  )
}

function BookDetail() {
  const { book, reviews } = Route.useLoaderData()
  const router = useRouter()
  const [busy, setBusy] = useState(false)

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = e.currentTarget // React nulls currentTarget after the first await
    const f = new FormData(form)
    setBusy(true)
    await postReview({ data: { id: book.id, author: String(f.get('author')), rating: Number(f.get('rating')), text: String(f.get('text')) } })
    await router.invalidate() // re-run the loader so the new review shows up
    setBusy(false)
    form.reset()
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
      <form data-testid="review-form" onSubmit={onSubmit}>
        <input name="author" placeholder="Your name" required />
        <input name="rating" type="number" min={1} max={5} defaultValue={5} />
        <input name="text" placeholder="Your review" required />
        <button type="submit" disabled={busy}>Add review</button>
      </form>
    </article>
  )
}
