import { Link, createFileRoute } from '@tanstack/react-router'
import { fetchBooks } from '~/server/fns'
import styles from './BookCard.module.css'

export const Route = createFileRoute('/')({
  loader: () => fetchBooks(), // isomorphic loader: runs on the server for the first request, via RPC on client navigations
  component: Home,
})

function Home() {
  const books = Route.useLoaderData()
  return (
    <>
      <h2>Books ({books.length})</h2>
      <ul className="book-list">
        {books.map((b) => (
          <li key={b.id} className={styles.card} data-testid="book-row">
            <Link to="/books/$id" params={{ id: String(b.id) }} className={styles.title}>{b.title}</Link>
            <span className={styles.meta}>{b.author} · {b.year}</span>
            <span className={styles.rating}>★ {b.rating.toFixed(1)}</span>
          </li>
        ))}
      </ul>
    </>
  )
}
