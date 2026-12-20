import { Link } from 'react-router'
import type { Route } from './+types/home'
import { getBooks } from '~/lib/books.server'
import styles from './BookCard.module.css'

// Runs only on the server (the .server import is stripped from the client bundle together with `loader`).
export function loader() {
  return { books: getBooks() }
}

export default function Home({ loaderData }: Route.ComponentProps) {
  const { books } = loaderData
  return (
    <>
      <h2>Books ({books.length})</h2>
      <ul className="book-list">
        {books.map((b) => (
          <li key={b.id} className={styles.card} data-testid="book-row">
            <Link to={`/books/${b.id}`} className={styles.title}>{b.title}</Link>
            <span className={styles.meta}>{b.author} · {b.year}</span>
            <span className={styles.rating}>★ {b.rating.toFixed(1)}</span>
          </li>
        ))}
      </ul>
    </>
  )
}
