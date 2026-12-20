// Progressive-enhancement server action: replays the <form action={serverFn}> post without any browser JS.
const base = process.argv[2]
const html = await (await fetch(`${base}/?__nojs`)).text()
const decode = (s) => s.replaceAll('&quot;', '"').replaceAll('&#x27;', "'").replaceAll('&amp;', '&')
const form = new FormData()
for (const m of html.matchAll(/<input type="hidden" name="([^"]*)"(?: value="([^"]*)")?/g)) {
  form.append(decode(m[1]), decode(m[2] ?? ''))
}
form.append('text', 'posted without JS')
console.log('hidden fields:', [...form.keys()].filter((k) => k !== 'text').join(', '))
const res = await fetch(`${base}/?__nojs`, { method: 'POST', body: form })
const after = (await res.text()).replaceAll('<!-- -->', '')
console.log('POST status:', res.status)
console.log('after:', after.match(/Neuromancer \(\d+ reviews\)/)?.[0])
