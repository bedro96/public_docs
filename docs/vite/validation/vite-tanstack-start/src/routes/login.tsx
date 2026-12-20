import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { login } from '~/server/fns'

export const Route = createFileRoute('/login')({ component: Login })

function Login() {
  const navigate = useNavigate()
  return (
    <section>
      <h2>Login</h2>
      <p>Demo sign-in sets a cookie (no real auth). Needs JavaScript: server functions are fetch RPCs.</p>
      <button
        type="button"
        data-testid="login"
        onClick={async () => {
          await login()
          await navigate({ to: '/admin' })
        }}
      >
        Sign in
      </button>
    </section>
  )
}
