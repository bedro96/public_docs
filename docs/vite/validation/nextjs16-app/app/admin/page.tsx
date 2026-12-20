import { Suspense } from 'react'
import { cookies } from 'next/headers'
import { redirect } from 'next/navigation'
import { logout } from '@/app/actions'
import { secretIsConfigured, sign } from '@/lib/secret'

export const metadata = { title: 'Admin' }

async function AdminContent() {
  const session = (await cookies()).get('session')?.value
  // proxy.ts only does an optimistic presence check; re-check close to the data.
  if (!session) redirect('/login')

  return (
    <>
      <p data-testid="admin-welcome">Welcome, admin. Session cookie present.</p>
      <p className="muted" data-testid="admin-secret">
        APP_SECRET configured on server: {String(secretIsConfigured())}; sample signature {sign('admin-page')}
      </p>
      <form action={logout}>
        <button type="submit">Log out</button>
      </form>
    </>
  )
}

export default function AdminPage() {
  return (
    <>
      <h1>Admin</h1>
      <Suspense fallback={<p>Checking session...</p>}>
        <AdminContent />
      </Suspense>
    </>
  )
}
