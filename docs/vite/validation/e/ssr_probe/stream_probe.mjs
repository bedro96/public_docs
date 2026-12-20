// Probe for slides e07/e09: prints every chunk of a streamed SSR response with arrival time.
// usage: node stream_probe.mjs http://127.0.0.1:5481/books/3
import http from 'node:http'

const url = process.argv[2]
const t0 = Date.now()
http.get(url, (res) => {
  console.log(`status ${res.statusCode}  transfer-encoding: ${res.headers['transfer-encoding'] ?? '-'}  content-type: ${res.headers['content-type']}`)
  let n = 0
  res.on('data', (d) => {
    n += 1
    const s = d.toString()
    console.log(`chunk ${n}: +${Date.now() - t0} ms, ${s.length} B, starts: ${JSON.stringify(s.slice(0, 48))}`)
  })
  res.on('end', () => console.log(`end: +${Date.now() - t0} ms`))
})
