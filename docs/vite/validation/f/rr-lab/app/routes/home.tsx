import { Link } from 'react-router'
import type { Route } from './+types/home'
import { getBooks } from '@/lib/books'
import { listRecentReviews } from '@/lib/reviews'
import { RatingHistogram } from '@/components/RatingHistogram'
import styles from './home.module.css'

export const meta: Route.MetaFunction = () => [{ title: 'Bookshelf' }]

// async Server Component -> loader: data ownership moves to the route
export async function loader() {
  return { books: await getBooks(), recent: await listRecentReviews(3) }
}

export default function Home({ loaderData }: Route.ComponentProps) {
  const { books, recent } = loaderData
  return (
    <>
      <h1>Books ({books.length})</h1>
      <ul className={styles.grid}>
        {books.map((book) => (
          <li key={book.id} className={styles.card}>
            <h3>
              <Link to={`/books/${book.id}`}>{book.title}</Link>
            </h3>
            <div className={styles.meta}>
              <span>
                {book.author}, {book.year}
              </span>
              <span className={styles.rating}>{book.rating.toFixed(1)}</span>
            </div>
          </li>
        ))}
      </ul>
      <RatingHistogram ratings={books.map((b) => b.rating)} />
      <h2>Recent reviews</h2>
      <ul data-testid="recent-list">
        {recent.map((r) => (
          <li key={r.id}>
            book #{r.bookId}: {r.text}
          </li>
        ))}
      </ul>
    </>
  )
}
