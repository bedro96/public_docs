import { createFileRoute, redirect } from '@tanstack/react-router'
import { checkSession } from '~/server/fns'

export const Route = createFileRoute('/admin')({
  // beforeLoad runs before the loader, on the server for document requests (-> HTTP 307) and in the browser for client navigations.
  beforeLoad: async () => {
    if (!(await checkSession())) throw redirect({ to: '/login' })
  },
  component: () => (
    <section>
      <h2 data-testid="admin-title">Admin</h2>
      <p>Rendered only for requests carrying the session cookie.</p>
    </section>
  ),
})
