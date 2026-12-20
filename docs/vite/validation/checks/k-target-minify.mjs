// (k) Which minifier / target does `vite build` use by default, and what does it do to TS/JSX?
// EXPECTED: resolved build.minify === 'oxc' (client) and SSR builds are not minified; build.target 'baseline-widely-available'
// resolves to chrome111/edge111/firefox114/safari16.4/ios16.4; the .tsx fixture is transformed by Oxc (types stripped, JSX ->
// automatic runtime jsx()/jsxs() from react/jsx-runtime); class static blocks / ?. / ?? are kept at the default target and
// lowered with build.target:'es2015'.
import { resolveConfig, build } from 'vite'
import { reporter, root } from './lib.mjs'

const r = reporter('k-target-minify', 'default build.target / minifier and what they output')
const client = await resolveConfig({ root, configFile: false, logLevel: 'silent' }, 'build', 'production', 'production')
r.info(`client build.minify=${JSON.stringify(client.build.minify)} target=${JSON.stringify(client.build.target)} cssMinify=${JSON.stringify(client.build.cssMinify)}`)
r.ok("default client minifier is 'oxc' (not esbuild/terser)", client.build.minify === 'oxc')
r.ok("default build.target 'baseline-widely-available' is resolved to a concrete browser list", Array.isArray(client.build.target) && client.build.target.includes('chrome111') && client.build.target.includes('safari16.4'), JSON.stringify(client.build.target))
const ssrOut = await build({ root, configFile: false, logLevel: 'silent', build: { ssr: 'src/jsx.tsx', write: false, rolldownOptions: { external: ['react', 'react/jsx-runtime'] } } })
const ssrCode = (Array.isArray(ssrOut) ? ssrOut[0] : ssrOut).output.find((o) => o.type === 'chunk').code
r.ok('SSR builds are NOT minified by default (readable multi-line output)', ssrCode.split('\n').length > 10 && /\n\t/.test(ssrCode), `${ssrCode.split('\n').length} lines`)

const bundle = async (opts) => {
  const out = await build({ root, configFile: false, logLevel: 'silent', build: { write: false, rolldownOptions: { input: { jsx: 'src/jsx.tsx' }, external: ['react', 'react/jsx-runtime'] }, ...opts } })
  return (Array.isArray(out) ? out[0] : out).output.find((o) => o.type === 'chunk').code
}
const min = await bundle({})
const pretty = await bundle({ minify: false })
const es2015 = await bundle({ minify: false, target: 'es2015' })
r.info(`default (minified, ${min.length} B):\n    ${min.trim().slice(0, 400)}`)
r.info(`minify:false, default target:\n${pretty.trim().split('\n').map((l) => '    ' + l).join('\n')}`)
r.ok('TypeScript types are stripped', !/interface Item|type Props|: Props|: ReactNode/.test(pretty))
r.ok('JSX is compiled by Oxc to the automatic runtime (react/jsx-runtime import, jsx()/jsxs() calls, no React.createElement for JSX)', /react\/jsx-runtime/.test(pretty) && /\bjsxs?\(/.test(pretty))
r.ok('default target keeps ?. and ?? untouched (baseline-widely-available supports them)', /\?\./.test(pretty) && /\?\?/.test(pretty))
r.ok('default target keeps the class static block', /static\s*\{/.test(pretty))
r.ok("with target 'es2015' optional chaining / nullish coalescing are lowered (no ?. / ??)", !/\?\.|\?\?/.test(es2015), (es2015.match(/.{0,40}label.{0,40}/) ?? [''])[0])
r.info(`es2015 output (excerpt):\n${es2015.trim().split('\n').slice(0, 25).map((l) => '    ' + l).join('\n')}`)
r.ok('minified output is smaller than unminified', min.length < pretty.length, `${min.length} < ${pretty.length}`)
r.done()
