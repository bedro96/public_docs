import type { NextConfig } from 'next'

const nextConfig: NextConfig = {
  // Cache Components: dynamic by default, opt in to caching with 'use cache'.
  cacheComponents: true,
  // Required companion setting in 16.4 (leaving it unset logs a warning).
  partialPrefetching: true,
}

export default nextConfig
