import { data } from 'react-router'
import type { Route } from './+types/book'
import { getBook } from '@/lib/books'
import { insertReview, listReviews } from '@/lib/reviews'
import { LikeButton } from '@/components/LikeButton'
import { ReviewForm } from '@/components/ReviewForm'

export async function loader({ params }: Route.LoaderArgs) {
  const book = await getBook(params.id)
  if (!book) throw data('Not found', { status: 404 })
  return { book, reviews: await listReviews(book.id) }
}

// generateMetadata({ params }) -> meta({ loaderData }); the "%s | Bookshelf" template is manual
export const meta: Route.MetaFunction = ({ loaderData }) => [
  { title: loaderData ? `${loaderData.book.title} | Bookshelf` : 'Not found | Bookshelf' },
]

// Server Action -> route action; after it returns, all active loaders revalidate
export async function action({ request, params }: Route.ActionArgs) {
  const form = await request.formData()
  const author = String(form.get('author') ?? '').trim()
  const text = String(form.get('text') ?? '').trim()
  const stars = Number(form.get('stars'))
  if (!author || !text || !Number.isInteger(stars) || stars < 1 || stars > 5) {
    return { ok: false, message: 'Author, text and 1-5 stars are required' }
  }
  await insertReview({ bookId: params.id, author, stars, text })
  return { ok: true, message: 'Thanks for your review!' }
}

export default function BookPage({ loaderData }: Route.ComponentProps) {
  const { book, reviews } = loaderData
  return (
    <article>
      <h1>{book.title}</h1>
      <p className="muted">
        {book.author}, {book.year}, rating {book.rating.toFixed(1)}
      </p>
      <p>{book.blurb}</p>
      <LikeButton bookTitle={book.title} />
      <section data-testid="reviews">
        <h2>
          Reviews (<span data-testid="review-count">{reviews.length}</span>)
        </h2>
        <ul data-testid="review-list">
          {reviews.map((r) => (
            <li key={r.id}>
              <strong>{r.author}</strong> {'★'.repeat(r.stars)}: {r.text}
            </li>
          ))}
        </ul>
      </section>
      <ReviewForm />
    </article>
  )
}
