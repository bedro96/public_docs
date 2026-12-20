import { sign } from '@/lib/secret.server'

export const hasSession = (request: Request) =>
  /(?:^|;\s*)session=/.test(request.headers.get('cookie') ?? '')

export const sessionCookie = (user: string) =>
  `session=${sign(`admin:${user}`)}; HttpOnly; SameSite=Lax; Path=/`

export const clearCookie = 'session=; Max-Age=0; Path=/'
