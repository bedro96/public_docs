import { useNavigate } from 'react-router'
import { SESSION_COOKIE } from '../lib/session.ts'

export function Login() {
  const navigate = useNavigate()
  return (
    <section>
      <h2>Login</h2>
      <p>Demo sign-in sets a cookie (no real auth).</p>
      <button
        type="button"
        data-testid="login"
        onClick={() => {
          document.cookie = `${SESSION_COOKIE}; path=/`
          void navigate('/admin')
        }}
      >
        Sign in
      </button>
    </section>
  )
}
