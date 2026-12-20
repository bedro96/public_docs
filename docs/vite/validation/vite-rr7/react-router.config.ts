import type { Config } from '@react-router/dev/config'

export default {
  ssr: true, // false = SPA mode (only the client build + a pre-rendered root shell)
} satisfies Config
