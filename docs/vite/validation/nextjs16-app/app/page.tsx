import { Suspense } from 'react'
import { connection } from 'next/server'
import Link from 'next/link'
import { getBooks } from '@/lib/books'
import { RecentReviews } from '@/components/RecentReviews'
import { RatingHistogram } from '@/components/RatingHistogram'
import styles from './page.module.css'

// Runtime (per-request) data must sit inside <Suspense> when cacheComponents is on.
async function RequestClock() {
  await connection()
  return <p className="muted" data-testid="request-clock">Rendered for this request at {new Date().toISOString()}</p>
}

export default async function HomePage() {
  const books = await getBooks()

  return (
    <>
      <h1>Books ({books.length})</h1>
      <Suspense fallback={<p className="muted" data-testid="clock-fallback">Loading request clock...</p>}>
        <RequestClock />
      </Suspense>
      <ul className={styles.grid}>
        {books.map((book) => (
          <li key={book.id} className={styles.card}>
            <h3>
              <Link href={`/books/${book.id}`}>{book.title}</Link>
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
      <RecentReviews />
    </>
  )
}
