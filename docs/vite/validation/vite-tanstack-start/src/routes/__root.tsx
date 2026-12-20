/// <reference types="vite/client" />
import { HeadContent, Link, Outlet, Scripts, createRootRoute } from '@tanstack/react-router'
import type { ReactNode } from 'react'
import cover from '~/assets/cover.png'
import appCss from '~/styles.css?url'

export const Route = createRootRoute({
  head: () => ({
    meta: [
      { charSet: 'utf-8' },
      { name: 'viewport', content: 'width=device-width, initial-scale=1' },
      { title: import.meta.env.VITE_APP_NAME },
    ],
    links: [{ rel: 'stylesheet', href: appCss }],
  }),
  component: RootComponent,
})

function RootComponent() {
  return (
    <RootDocument>
      <div className="shell">
        <header>
          <img src={cover} alt="Bookshelf cover" width={96} height={54} data-testid="cover" />
          <h1 data-testid="app-name">{import.meta.env.VITE_APP_NAME}</h1>
          <nav>
            <Link to="/" activeOptions={{ exact: true }}>Books</Link>
            <Link to="/about">About</Link>
            <Link to="/admin">Admin</Link>
          </nav>
        </header>
        <main>
          <Outlet />
        </main>
        <footer>
          mode: {import.meta.env.MODE} · <span data-testid="secret-in-client">{String(import.meta.env.API_SECRET)}</span>
        </footer>
      </div>
    </RootDocument>
  )
}

function RootDocument({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <head>
        <HeadContent />
      </head>
      <body>
        {children}
        <Scripts />
      </body>
    </html>
  )
}
