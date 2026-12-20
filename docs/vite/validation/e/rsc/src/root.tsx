import { submitReview } from './actions.ts'
import { listBooks } from './data.ts'
import { LikeButton } from './LikeButton.tsx'

export function Root(_props: { url: URL }) {
  return (
    <html lang="ko">
      <head>
        <meta charSet="UTF-8" />
        <title>Bookshelf (Vite RSC)</title>
      </head>
      <body>
        <Bookshelf />
      </body>
    </html>
  )
}

// async Server Component: runs only in the `rsc` environment, never shipped to the browser
async function Bookshelf() {
  const books = await listBooks()
  return (
    <main>
      <h1>Bookshelf</h1>
      <ul>
        {books.map((b) => (
          <li key={b.id}>
            {b.title} ({b.reviews.length} reviews)
          </li>
        ))}
      </ul>
      <LikeButton />
      <form action={submitReview}>
        <input type="hidden" name="id" value="2" />
        <input name="text" />
        <button>Add review</button>
      </form>
    </main>
  )
}
