import { Links, Meta, Outlet, Scripts, ScrollRestoration, isRouteErrorResponse } from 'react-router'
import type { Route } from './+types/root'
import './styles.css'

// The root route renders the whole HTML document; <Links/> <Meta/> <Scripts/> are filled from the route manifest.
export function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <head>
        <meta charSet="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <title>{import.meta.env.VITE_APP_NAME}</title>
        <Meta />
        <Links />
      </head>
      <body>
        {children}
        <ScrollRestoration />
        <Scripts />
      </body>
    </html>
  )
}

export default function Root() {
  return <Outlet />
}

export function ErrorBoundary({ error }: Route.ErrorBoundaryProps) {
  const status = isRouteErrorResponse(error) ? error.status : 500
  return (
    <main className="shell">
      <h1 data-testid="error-status">{status}</h1>
      <p>{isRouteErrorResponse(error) ? error.statusText || 'Error' : 'Unexpected error'}</p>
    </main>
  )
}
