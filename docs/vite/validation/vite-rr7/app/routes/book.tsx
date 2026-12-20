import { Suspense, useState } from 'react'
import { Await, Form, useNavigation } from 'react-router'
import type { Route } from './+types/book'
import { addReview, getBook, getRelated, getReviews } from '~/lib/books.server'

export function loader({ params }: Route.LoaderArgs) {
  const book = getBook(Number(params.id))
  if (!book) throw new Response('Not found', { status: 404, statusText: 'Not Found' })
  // `related` is NOT awaited: the promise is serialized and streamed after the shell (React Router "single fetch" streaming).
  return { book, reviews: getReviews(book.id), related: getRelated(book.id) }
}

export async function action({ request, params }: Route.ActionArgs) {
  const form = await request.formData()
  addReview(Number(params.id), {
    author: String(form.get('author')),
    rating: Number(form.get('rating') ?? 5),
    text: String(form.get('text')),
  })
  return { ok: true } // after an action, every active loader is revalidated automatically
}

function LikeButton() {
  const [likes, setLikes] = useState(0)
  return (
    <button type="button" data-testid="like" onClick={() => setLikes((n) => n + 1)}>
      ♥ Like ({likes})
    </button>
  )
}

export default function BookDetail({ loaderData }: Route.ComponentProps) {
  const { book, reviews, related } = loaderData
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
        <Await resolve={related}>
          {(items) => (
            <ul data-testid="related">
              {items.map((b) => <li key={b.id}>{b.title}</li>)}
            </ul>
          )}
        </Await>
      </Suspense>
    </article>
  )
}
