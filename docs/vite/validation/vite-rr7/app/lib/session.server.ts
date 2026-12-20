// `.server.ts` files are server-only: importing one from client code is a build error.
export const SESSION_COOKIE = 'bookshelf_session'

export function hasSession(request: Request): boolean {
  const cookie = request.headers.get('cookie') ?? ''
  return cookie.split(/;\s*/).includes(`${SESSION_COOKIE}=demo`)
}

// Plain header on purpose: createCookie() would encode the value, but the shared e2e contract is the literal `demo`.
export const sessionHeader = `${SESSION_COOKIE}=demo; Path=/; HttpOnly; SameSite=Lax`
