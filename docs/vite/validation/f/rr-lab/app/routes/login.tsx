import { Form, redirect } from 'react-router'
import type { Route } from './+types/login'
import { sessionCookie } from '@/lib/session.server'

export const meta: Route.MetaFunction = () => [{ title: 'Login | Bookshelf' }]

// login(formData) Server Action: cookies().set + redirect() -> Set-Cookie header + redirect()
export async function action({ request }: Route.ActionArgs) {
  const user = String((await request.formData()).get('user') ?? '')
  if (!user) return redirect('/login')
  return redirect('/admin', { headers: { 'Set-Cookie': sessionCookie(user) } })
}

export default function Login() {
  return (
    <>
      <h1>Login</h1>
      <p className="muted">Demo only: any user name sets a session cookie.</p>
      <Form method="post">
        <input name="user" placeholder="user name" required />{' '}
        <button type="submit" data-testid="login-submit">
          Log in
        </button>
      </Form>
    </>
  )
}
