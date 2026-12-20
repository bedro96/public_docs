import './index.css' // CSS imports in Server Components are collected and injected by the plugin
import styles from './BookCard.module.css'
import cover from './assets/cover.png'
import { addReview } from './actions.ts'
import { books, getBook, getReviews } from './books.ts'
import { LikeButton } from './LikeButton.tsx'

const APP_NAME = import.meta.env.VITE_APP_NAME ?? 'Bookshelf'

export function Root(props: { url: URL }) {
  return (
    <html lang="en">
      <head>
        <meta charSet="UTF-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1.0" />
        <title>{APP_NAME}</title>
      </head>
      <body>
        <main>
          <h1 data-testid="app-name">{APP_NAME}</h1>
          <nav>
            <a href="/">Books</a>
            <a href="/about">About</a>
          </nav>
          <Page url={props.url} />
        </main>
      </body>
    </html>
  )
}

// Hand-rolled routing: RSC itself has no router. Real frameworks (React Router RSC mode, Waku, Next.js) provide one.
function Page({ url }: { url: URL }) {
  const { pathname } = url
  const detail = pathname.match(/^\/books\/(\d+)\/?$/)
  if (pathname === '/') return <Home />
  if (detail) return <BookDetail id={Number(detail[1])} />
  if (pathname === '/about') return <About />
  return <p data-testid="not-found">Not found: {pathname}</p>
}

function Home() {
  return (
    <ul className="books">
      {books.map((b) => (
        <li key={b.id} data-testid="book-row" className={styles.card}>
          <img src={cover} alt="" />
          <div>
            <a href={`/books/${b.id}`} data-testid="book-title">{b.title}</a>
            <div className={styles.meta}>{b.author} · {b.year}</div>
          </div>
          <span>★ {b.rating.toFixed(1)}</span>
        </li>
      ))}
    </ul>
  )
}

function BookDetail({ id }: { id: number }) {
  const book = getBook(id)
  if (!book) return <p data-testid="not-found">No such book: {id}</p>
  const reviews = getReviews(id)
  return (
    <article>
      <h2 data-testid="book-title">{book.title}</h2>
      <p className={styles.meta}>{book.author} · {book.year} · ★ {book.rating.toFixed(1)}</p>
      <p>{book.summary}</p>
      <LikeButton />
      <h3>Reviews</h3>
      <ul data-testid="reviews">
        {reviews.map((r) => (
          <li key={r.id}>{r.author} ({r.rating}★): {r.text}</li>
        ))}
      </ul>
      <form data-testid="review-form" className="review" action={addReview.bind(null, id)}>
        <input name="author" placeholder="author" required />
        <input name="rating" type="number" min={1} max={5} defaultValue={5} />
        <textarea name="text" placeholder="review" required />
        <button type="submit">Add review</button>
      </form>
    </article>
  )
}

function About() {
  return (
    <section>
      <h2>About</h2>
      <p data-testid="about">React Server Components with @vitejs/plugin-rsc on Vite 8.</p>
      <p data-testid="server-secret">Server secret configured: {String(Boolean(process.env.API_SECRET))}</p>
    </section>
  )
}
