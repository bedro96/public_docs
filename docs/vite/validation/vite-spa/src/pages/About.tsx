import { useEffect, useState } from 'react'

// import.meta.glob with a lazy loader: each matched file becomes its own chunk.
const pages = import.meta.glob('../content/*.md', { query: '?raw', import: 'default' })

export function About() {
  const [text, setText] = useState('')
  useEffect(() => {
    void (pages['../content/about.md'] as () => Promise<string>)().then(setText)
  }, [])
  return (
    <section>
      <h2>About</h2>
      <pre data-testid="about-text">{text}</pre>
      <p data-testid="glob-keys">{Object.keys(pages).join(', ')}</p>
    </section>
  )
}
