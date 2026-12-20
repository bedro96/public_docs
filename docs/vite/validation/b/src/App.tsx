import { lazy, Suspense, useState } from 'react'
import { env } from 'virtual:build-info'
import cover from './cover.svg'
import styles from './App.module.css'
import { books } from './books.ts'
import { LikeButton } from './LikeButton.tsx'

const Details = lazy(() => import('./Details.tsx'))
const notes = import.meta.glob('./content/*.md', { query: '?raw', import: 'default' })

export function App() {
  const [open, setOpen] = useState(false)
  return (
    <main className={styles.shelf}>
      <h1>
        <img src={cover} alt="" /> {import.meta.env.VITE_APP_NAME} ({env}) v{__APP_VERSION__}
      </h1>
      {books.map((b) => (
        <div key={b.id} className={styles.row}>
          {b.title} - {b.author} ({b.year}) <LikeButton />
        </div>
      ))}
      <button onClick={() => setOpen(true)}>details ({Object.keys(notes).length} notes)</button>
      {open && (
        <Suspense fallback="loading">
          <Details />
        </Suspense>
      )}
    </main>
  )
}
