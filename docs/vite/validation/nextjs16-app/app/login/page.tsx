import { login } from '@/app/actions'

export const metadata = { title: 'Login' }

export default function LoginPage() {
  return (
    <>
      <h1>Login</h1>
      <p className="muted">Demo only: any user name sets a session cookie.</p>
      <form action={login}>
        <input name="user" placeholder="user name" required />{' '}
        <button type="submit" data-testid="login-submit">
          Log in
        </button>
      </form>
    </>
  )
}
