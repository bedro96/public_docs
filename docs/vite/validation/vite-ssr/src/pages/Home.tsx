import { Link, useLoaderData } from 'react-router'
import type { Book } from '../lib/data.ts'
import styles from './BookCard.module.css'

export function Home() {
  const books = useLoaderData() as Book[]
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
