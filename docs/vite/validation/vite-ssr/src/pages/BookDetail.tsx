import { Suspense, use, useState } from 'react'
import { Form, useLoaderData, useNavigation } from 'react-router'
import { getRelated, type Book, type Review } from '../lib/data.ts'

function LikeButton() {
  const [likes, setLikes] = useState(0)
  return (
    <button type="button" data-testid="like" onClick={() => setLikes((n) => n + 1)}>
      ♥ Like ({likes})
    </button>
  )
}

// Suspends: on the server the shell is flushed first, this block streams in later.
function Related({ id }: { id: string }) {
  const items = use(getRelated(id))
  return (
    <ul data-testid="related">
      {items.map((b) => <li key={b.id}>{b.title}</li>)}
    </ul>
  )
}

export function BookDetail() {
  const { book, reviews } = useLoaderData() as { book: Book; reviews: Review[] }
  const nav = useNavigation()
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
      <Form method="post" data-testid="review-form">
        <input name="author" placeholder="Your name" required />
        <input name="rating" type="number" min={1} max={5} defaultValue={5} />
        <input name="text" placeholder="Your review" required />
        <button type="submit" disabled={nav.state !== 'idle'}>Add review</button>
      </Form>
      <h3>Related</h3>
      <Suspense fallback={<p data-testid="related-fallback">Loading related…</p>}>
        <Related id={String(book.id)} />
      </Suspense>
    </article>
  )
}
