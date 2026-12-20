import { Form, redirect } from 'react-router'
import type { Route } from './+types/admin'
import { hasSession } from '@/lib/session.server'
import { secretIsConfigured, sign } from '@/lib/secret.server'

// proxy.ts (matcher /admin/:path*) -> route middleware: guard lives next to the route
const requireSession: Route.MiddlewareFunction = async ({ request }, next) => {
  if (!hasSession(request)) throw redirect('/login') // status: 302 (Next proxy sample: 307)
  return next()
}
export const middleware: Route.MiddlewareFunction[] = [requireSession]

export const meta: Route.MetaFunction = () => [{ title: 'Admin | Bookshelf' }]

export function loader() {
  return { configured: secretIsConfigured(), signature: sign('admin-page') }
}

export default function Admin({ loaderData }: Route.ComponentProps) {
  return (
    <>
      <h1>Admin</h1>
      <p data-testid="admin-welcome">Welcome, admin. Session cookie present.</p>
      <p className="muted" data-testid="admin-secret">
        APP_SECRET configured on server: {String(loaderData.configured)}; sample signature {loaderData.signature}
      </p>
      <Form method="post" action="/logout">
        <button type="submit">Log out</button>
      </Form>
    </>
  )
}
