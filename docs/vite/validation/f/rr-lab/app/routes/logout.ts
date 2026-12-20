import { redirect } from 'react-router'
import { clearCookie } from '@/lib/session.server'

export function action() {
  return redirect('/login', { headers: { 'Set-Cookie': clearCookie } })
}
