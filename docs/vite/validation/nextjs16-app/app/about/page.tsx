import type { Metadata } from 'next'
import Image from 'next/image'
import shelf from '@/assets/shelf.png'

export const metadata: Metadata = { title: 'About' }

// No request-time data: prerendered at build time.
export default function AboutPage() {
  return (
    <>
      <h1>About Bookshelf</h1>
      <p>A tiny fictional library used to compare Next.js 16 and Vite stacks.</p>
      <Image src={shelf} alt="Colorful books on a shelf" priority style={{ width: '100%', height: 'auto' }} />
    </>
  )
}
