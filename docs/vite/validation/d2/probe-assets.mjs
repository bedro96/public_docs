// Probe 4 - d15: how Vite treats images and fonts without next/image / next/font.
// EXPECTED: (1) an imported asset smaller than build.assetsInlineLimit (4096 B) is inlined as a data: URI,
// a larger one is emitted as assets/<name>-<hash>.<ext>; (2) `@fontsource-variable/inter` ships @font-face CSS +
// woff2 files - Vite hashes and emits them (self-hosted, no Google request); (3) vite-imagetools turns
// `?w=300&format=webp` into a resized WebP at BUILD time (no runtime /_next/image-like endpoint).
import { mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { deflateSync } from 'node:zlib'
import { imagetools } from 'vite-imagetools'
import { build } from 'vite'

const here = dirname(fileURLToPath(import.meta.url))
const work = join(here, '.work', 'fixture-assets')
const outDir = join(here, '.work', 'dist-assets')
rmSync(work, { recursive: true, force: true })
rmSync(outDir, { recursive: true, force: true })
mkdirSync(join(work, 'src'), { recursive: true })

// Minimal PNG writer (RGB gradient) so the probe needs no binary fixture files.
const crcTable = Array.from({ length: 256 }, (_, n) => {
  let c = n
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1
  return c >>> 0
})
const crc32 = (buf) => {
  let c = 0xffffffff
  for (const b of buf) c = crcTable[(c ^ b) & 0xff] ^ (c >>> 8)
  return (c ^ 0xffffffff) >>> 0
}
const chunk = (type, data) => {
  const len = Buffer.alloc(4)
  len.writeUInt32BE(data.length)
  const body = Buffer.concat([Buffer.from(type), data])
  const crc = Buffer.alloc(4)
  crc.writeUInt32BE(crc32(body))
  return Buffer.concat([len, body, crc])
}
const png = (w, h) => {
  const raw = Buffer.alloc((w * 3 + 1) * h)
  for (let y = 0; y < h; y++) {
    const row = y * (w * 3 + 1)
    for (let x = 0; x < w; x++) {
      raw[row + 1 + x * 3] = (x * 255) / w
      raw[row + 2 + x * 3] = (y * 255) / h
      raw[row + 3 + x * 3] = ((x + y) * 7) & 255
    }
  }
  const ihdr = Buffer.alloc(13)
  ihdr.writeUInt32BE(w, 0)
  ihdr.writeUInt32BE(h, 4)
  ihdr[8] = 8
  ihdr[9] = 2
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ihdr), chunk('IDAT', deflateSync(raw)), chunk('IEND', Buffer.alloc(0))])
}
writeFileSync(join(work, 'src', 'small.png'), png(8, 8))
writeFileSync(join(work, 'src', 'big.png'), png(800, 600))
writeFileSync(join(work, 'index.html'), '<!doctype html><html><body><script type="module" src="/src/main.ts"></script></body></html>')
writeFileSync(
  join(work, 'src', 'main.ts'),
  [
    "import '@fontsource-variable/inter'",
    "import small from './small.png'",
    "import big from './big.png'",
    "import resized from './big.png?w=300&format=webp'",
    'console.log(small, big, resized)',
  ].join('\n'),
)

await build({
  root: work,
  configFile: false,
  logLevel: 'silent',
  plugins: [imagetools()],
  build: { outDir, emptyOutDir: true },
})

const assets = readdirSync(join(outDir, 'assets'))
const size = (f) => statSync(join(outDir, 'assets', f)).size
const js = readFileSync(join(outDir, 'assets', assets.find((f) => f.endsWith('.js'))), 'utf8')
const css = assets.filter((f) => f.endsWith('.css')).map((f) => readFileSync(join(outDir, 'assets', f), 'utf8')).join('\n')
const out = {
  sourceBytes: { 'small.png': statSync(join(work, 'src', 'small.png')).size, 'big.png': statSync(join(work, 'src', 'big.png')).size },
  smallInlinedAsDataUri: /data:image\/png;base64/.test(js),
  emittedPng: assets.filter((f) => f.endsWith('.png')).map((f) => [f, size(f)]),
  emittedWebp: assets.filter((f) => f.endsWith('.webp')).map((f) => [f, size(f)]),
  woff2Count: assets.filter((f) => f.endsWith('.woff2')).length,
  woff2Sample: assets.filter((f) => f.endsWith('.woff2')).slice(0, 3).map((f) => [f, size(f)]),
  fontFaceBlocks: (css.match(/@font-face/g) ?? []).length,
  fontFaceUsesHashedUrl: /url\(\/assets\/inter[^)]*-[A-Za-z0-9_-]{8}\.woff2\)/.test(css),
}
console.log(JSON.stringify(out, null, 2))
mkdirSync(join(here, 'results'), { recursive: true })
writeFileSync(join(here, 'results', 'assets.json'), JSON.stringify(out, null, 2) + '\n')
rmSync(outDir, { recursive: true, force: true })
rmSync(work, { recursive: true, force: true })
