import 'server-only'
import { createHmac } from 'node:crypto'

// APP_SECRET is read only on the server; no NEXT_PUBLIC_ prefix, so Next.js
// never inlines it into client bundles.
export function sign(payload: string): string {
  const secret = process.env.APP_SECRET ?? 'dev-fallback'
  return createHmac('sha256', secret).update(payload).digest('hex').slice(0, 16)
}

export function secretIsConfigured(): boolean {
  return Boolean(process.env.APP_SECRET)
}
