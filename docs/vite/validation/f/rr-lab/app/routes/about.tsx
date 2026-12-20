import type { Route } from './+types/about'
import shelf from '@/assets/shelf.png'

export const meta: Route.MetaFunction = () => [{ title: 'About | Bookshelf' }]

// CDN cache header replaces a static/ISR-like page: the framework does not cache for you
export function headers() {
  return { 'Cache-Control': 'public, s-maxage=60, stale-while-revalidate=600' }
}

export default function About() {
  return (
    <>
      <h1>About Bookshelf</h1>
      <p>A tiny fictional library used to compare Next.js 16 and Vite stacks.</p>
      {/* a plain URL string from Vite: no resizing/format negotiation as next/image does */}
      <img src={shelf} alt="Colorful books on a shelf" style={{ width: '100%', height: 'auto' }} data-testid="about-img" />
    </>
  )
}
