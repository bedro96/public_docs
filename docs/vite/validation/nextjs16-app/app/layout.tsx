import type { Metadata } from 'next'
import Link from 'next/link'
import './globals.css'

export const metadata: Metadata = {
  title: { default: 'Bookshelf', template: '%s | Bookshelf' },
  description: 'Bookshelf: sample app for the Next.js 16 vs Vite comparison',
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <nav className="site-nav">
          <strong>{process.env.NEXT_PUBLIC_APP_NAME}</strong>
          <Link href="/">Books</Link>
          <Link href="/about">About</Link>
          <Link href="/admin">Admin</Link>
        </nav>
        <main className="container">{children}</main>
      </body>
    </html>
  )
}
