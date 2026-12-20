import { Link } from 'react-router'
import type { Book } from '../lib/api.ts'
import styles from './BookCard.module.css'

export function BookCard({ book }: { book: Book }) {
  return (
    <li className={styles.card} data-testid="book-row">
      <Link to={`/books/${book.id}`} className={styles.title}>{book.title}</Link>
      <span className={styles.meta}>{book.author} · {book.year}</span>
      <span className={styles.rating}>★ {book.rating.toFixed(1)}</span>
    </li>
  )
}
