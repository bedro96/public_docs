import { createFileRoute } from '@tanstack/react-router'

export const Route = createFileRoute('/about')({ component: About })

function About() {
  return (
    <section>
      <h2>About</h2>
      <p data-testid="about-text">Bookshelf is the sample app used to compare Vite and Next.js. Rendered on the server first, then hydrated.</p>
    </section>
  )
}
