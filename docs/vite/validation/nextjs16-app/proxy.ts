import { NextResponse, type NextRequest } from 'next/server'

// proxy.ts replaces middleware.ts in Next.js 16 and runs on the Node.js runtime.
export function proxy(request: NextRequest) {
  if (!request.cookies.has('session')) {
    return NextResponse.redirect(new URL('/login', request.url))
  }
  return NextResponse.next()
}

export const config = {
  matcher: ['/admin/:path*'],
}
