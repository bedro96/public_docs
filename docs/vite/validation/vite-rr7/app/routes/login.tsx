import { Form, redirect } from 'react-router'
import { sessionHeader } from '~/lib/session.server'

// A plain <Form method="post"> works without JavaScript: the action sets the cookie and redirects.
export function action() {
  return redirect('/admin', { headers: { 'Set-Cookie': sessionHeader } })
}

export default function Login() {
  return (
    <section>
      <h2>Login</h2>
      <p>Demo sign-in sets a cookie (no real auth).</p>
      <Form method="post">
        <button type="submit" data-testid="login">Sign in</button>
      </Form>
    </section>
  )
}
