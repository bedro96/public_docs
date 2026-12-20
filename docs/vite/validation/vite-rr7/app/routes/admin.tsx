import { redirect } from 'react-router'
import type { Route } from './+types/admin'
import { hasSession } from '~/lib/session.server'

// Route middleware (stable in React Router v8; `future.v8_middleware` in late v7): runs before the loaders of this route
// (and its children) for document requests AND for client navigations (as a single-fetch request to the server).
const requireSession: Route.MiddlewareFunction = async ({ request }, next) => {
  if (!hasSession(request)) throw redirect('/login')
  return next()
}
export const middleware: Route.MiddlewareFunction[] = [requireSession]

export function loader() {
  return { secret: 'only for signed-in users' }
}

export default function Admin() {
  return (
    <section>
      <h2 data-testid="admin-title">Admin</h2>
      <p>Rendered only for requests carrying the session cookie.</p>
    </section>
  )
}
