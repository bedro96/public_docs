# Vite 8.4.4 claim checks

Node v24.22.3, 2 CPUs, generated 2026-12-20T04:55:12.107Z.

| check | title | result | assertions | ms |
|---|---|---|---|---|
| a-on-demand-transform | dev server transforms on demand | PASS | 8/8 | 819 |
| b-url-shapes | /@vite/client, /@id/, /@fs/ URL shapes | PASS | 7/7 | 1882 |
| c-prebundle | dependency pre-bundling (optimizeDeps) | PASS | 7/7 | 2770 |
| d-env-define | import.meta.env exposure + define in dev vs build | PASS | 9/9 | 1654 |
| e-hmr | HMR websocket frames and accept() boundaries | PASS | 6/6 | 2854 |
| f-plugin-hooks | plugin hook order and virtual module | PASS | 7/7 | 1739 |
| g-build-output | production build: chunks, hashes, modulepreload, manifest | PASS | 14/14 | 1023 |
| h-chunking | manualChunks vs output.codeSplitting (Rolldown) | PASS | 6/6 | 1159 |
| i-fs-strict | server.fs.strict blocks outside-root reads; extended mode | PASS | 9/9 | 2852 |
| j-environment-api | Environment API: environments + module runner | PASS | 10/10 | 1361 |
| k-target-minify | default build.target / minifier and what they output | PASS | 9/9 | 615 |

## a-on-demand-transform

```text
CHECK a-on-demand-transform: dev server transforms on demand
  PASS index.html request transforms no source module  [transformed=[]]
  PASS after GET /src/main.ts only main.ts was transformed  [["/src/main.ts"]]
  PASS a.ts is already a node in the module graph (found via import analysis)
  PASS ...but a.ts has NOT been transformed yet (transformResult is null)
  PASS after GET /src/a.ts it is transformed  [["/src/main.ts","/src/a.ts"]]
  PASS b.ts (imported by a.ts) still not transformed
  PASS unused.ts never transformed
  PASS unused.ts has no module-graph node at all
  INFO transform order: /src/main.ts -> /src/a.ts
  INFO module graph size (urlToModuleMap): 8
RESULT a-on-demand-transform PASS
```

## b-url-shapes

```text
CHECK b-url-shapes: /@vite/client, /@id/, /@fs/ URL shapes
  PASS index.html injects <script type="module" src="/@vite/client">
  PASS /@vite/client is served as JS (HMR client)
  PASS virtual module import rewritten to /@id/__x00__virtual:demo  [/@id/__x00__virtual:demo]
  PASS GET /@id/__x00__virtual:demo returns the load() output
  PASS import outside root rewritten to /@fs/<absolute path>  [/@fs/home/azureuser/public_docs/docs/vite/validation/checks/shared/ext.ts]
  PASS GET /@fs/<abs>/shared/ext.ts -> 200 (outside root, allowed via server.fs.allow)
  PASS bare import rewritten to /node_modules/.vite/deps/*.js?v=
  INFO sample rewritten imports:
    import __vite__cjsImport1_react from "/node_modules/.vite/deps/react.js?v=6e04ed5d";
    import { chunk } from "/node_modules/.vite/deps/lodash-es.js?v=0539161a";
    import ext from "/@fs/home/azureuser/public_docs/docs/vite/validation/checks/shared/ext.ts";
RESULT b-url-shapes PASS
```

## c-prebundle

```text
CHECK c-prebundle: dependency pre-bundling (optimizeDeps)
  PASS node_modules/.vite/deps exists after first start  [fixture/node_modules/.vite/deps]
  PASS _metadata.json lists react and lodash-es  [lodash-es, react]
  PASS _metadata.json has browserHash + lockfileHash  [browserHash=20fac0f2]
  PASS deps/*.js bundles written  [lodash-es.js, react.js]
  PASS bare imports rewritten to /node_modules/.vite/deps/*.js?v=<hash>  [/node_modules/.vite/deps/lodash-es.js?v=5083eec7]
  PASS lodash-es: many source files collapsed into one pre-bundled file  [644 files in package -> deps/lodash-es.js (506531 B)]
  PASS pre-bundled dep served with immutable cache header  [max-age=31536000,immutable]
  INFO the ?v= value is the in-memory per-dep browserHash (5dbbc262); _metadata.json top-level browserHash=20fac0f2 can differ between runs, do not rely on it
  INFO cold first request incl. dep optimization: 743 ms (environment-specific; not a benchmark)
RESULT c-prebundle PASS
```

## d-env-define

```text
CHECK d-env-define: import.meta.env exposure + define in dev vs build
  INFO dev import.meta.env keys: BASE_URL, DEV, MODE, PROD, SSR, VITE_PUBLIC
  PASS dev: import.meta.env contains VITE_PUBLIC
  PASS dev: import.meta.env does NOT contain SECRET_KEY
  PASS dev: built-in keys MODE/DEV/PROD/BASE_URL/SSR present
  PASS dev: define key kept as a free identifier in the module (not textually replaced)  [export const version = __APP_VERSION__;]
  PASS dev: /@vite/env assigns the define value to globalThis at runtime  [const defines = {"__APP_VERSION__": "1.2.3-demo"};]
  INFO build output of env.ts (minify:false):
    // fixture/src/env.ts
    console.log("hello", void 0, "1.2.3-demo");
    
  PASS build: VITE_PUBLIC replaced statically with "hello"
  PASS build: SECRET_KEY value absent from the bundle
  PASS build: SECRET_KEY lookup became undefined (no value)
  PASS build: define replaced with the literal 1.2.3-demo
RESULT d-env-define PASS
```

## e-hmr

```text
CHECK e-hmr: HMR websocket frames and accept() boundaries
  PASS first frame is {type:"connected"}  [{"type":"connected"}]
  INFO self-accepting edit -> update:js-update|/src/hmr/accepting.ts|/src/hmr/accepting.ts
  PASS self-accepting module: js-update with path === acceptedPath
  INFO dependency edit (boundary accepts it) -> update:js-update|/src/hmr/boundary.ts|/src/hmr/inner.ts
  PASS boundary.ts accepts inner.ts: js-update path=boundary.ts acceptedPath=inner.ts
  INFO no-boundary edit -> full-reload:
  PASS module with no accepter in its importer chain: full-reload
  INFO css imported from JS edit -> update:js-update|/src/hmr/style.css|/src/hmr/style.css
  PASS CSS imported from JS: js-update of the style.css proxy module (not css-update)
  INFO css referenced by <link> in index.html edit -> update:css-update|/src/hmr/linked.css?direct|/src/hmr/linked.css?direct
  PASS CSS referenced from HTML <link>: update frame with css-update (swaps <link> href, no JS re-run)
  INFO all frames: ["connected","update","update","full-reload","update","update"]
RESULT e-hmr PASS
```

## f-plugin-hooks

```text
CHECK f-plugin-hooks: plugin hook order and virtual module
  INFO dev order: config -> configResolved -> configureServer -> buildStart -> transformIndexHtml -> transform(/src/virtual.ts) -> resolveId(virtual:demo) -> load(\0virtual:demo) -> transform(\0virtual:demo) -> handleHotUpdate(/src/unused.ts) -> handleHotUpdate(/src/unused.ts) -> closeBundle -> closeBundle
  PASS config < configResolved < configureServer
  PASS transformIndexHtml runs on the GET / request
  PASS virtual module: resolveId -> load -> transform
  PASS handleHotUpdate fires for the touched file
  PASS virtual module is served at /@id/__x00__virtual:demo
  INFO build order: config -> configResolved -> buildStart -> transform(/src/virtual.ts) -> resolveId(virtual:demo) -> load(\0virtual:demo) -> transform(\0virtual:demo) -> generateBundle -> closeBundle
  PASS build order: config < configResolved < buildStart < resolveId(virtual:demo) < load(\0virtual:demo) < generateBundle < closeBundle  [0,1,2,4,5,7,8]
  PASS configureServer / handleHotUpdate never run in build
RESULT f-plugin-hooks PASS
```

## g-build-output

```text
CHECK g-build-output: production build: chunks, hashes, modulepreload, manifest
  INFO dist/assets:
    index-BNrpcNtI.css  22 B
    index-By8tsJZv.js  6599 B
    lazy-DRij0aeN.js  84 B
    lazy2-DCmY8n9p.js  85 B
    shuffle-B5IrOQHc.js  2761 B
  PASS every file name carries an 8-char content hash
  PASS entry chunk index-<hash>.js exists
  PASS lazy.ts and lazy2.ts became separate chunks
  PASS the lodash code shared by both lazy chunks was hoisted into a shared chunk  [index-By8tsJZv.js, lazy-DRij0aeN.js, lazy2-DCmY8n9p.js, shuffle-B5IrOQHc.js]
  PASS index.html <script type="module" crossorigin> points at the hashed entry  [/assets/index-By8tsJZv.js]
  INFO modulepreload links in index.html: []
  INFO entry static imports: []
  PASS modulepreload links == the entry's static chunk imports (none here: react+lodash are inlined into the entry; see check h for a vendor chunk)
  PASS lazy chunks are NOT modulepreloaded in the HTML (loaded on demand)
  INFO __vite__mapDeps table injected into the entry: ["assets/lazy-DRij0aeN.js","assets/shuffle-B5IrOQHc.js","assets/lazy2-DCmY8n9p.js"]
  PASS dynamic imports are wrapped by the preload helper: helper(() => import("./lazy-<hash>.js"), __vite__mapDeps([..]))  [.all([Q(()=>import(`./lazy-DRij0aeN.js`),__vite__mapDeps([0,1])),Q(()=]
  PASS the preload deps of lazy.ts include the shared shuffle-<hash>.js chunk
  PASS shared chunk imports back from the entry chunk (Rolldown keeps shared modules where their owner lives)
  PASS modulepreload polyfill is bundled into the entry (feature-detects relList.supports)
  PASS build.manifest writes .vite/manifest.json
  INFO manifest entry: {"file":"assets/index-By8tsJZv.js","name":"index","src":"index.html","isEntry":true,"dynamicImports":["src/lazy.ts","src/lazy2.ts"],"css":["assets/index-BNrpcNtI.css"]}
  PASS manifest entry has file + dynamicImports (lazy chunks) + isEntry
  PASS manifest maps source keys like src/lazy.ts to hashed files
RESULT g-build-output PASS
```

## h-chunking

```text
CHECK h-chunking: manualChunks vs output.codeSplitting (Rolldown)
  INFO codeSplitting.groups -> files=index-BBP4KGr0.js, lazy-KlgxjVYx.js, lazy2-CbIz1cF0.js, vendor-Dg8nh2wR.js | preload=vendor-Dg8nh2wR.js | warnings=[]
  PASS output.codeSplitting.groups creates vendor-<hash>.js
  PASS the vendor chunk is <link rel="modulepreload">ed from index.html (it is a static import of the entry)
  PASS no warnings for the supported option
  INFO manualChunks(function) -> files=index-BBP4KGr0.js, lazy-KlgxjVYx.js, lazy2-CbIz1cF0.js, vendor-Dg8nh2wR.js | warnings=[] | failure=null
  PASS manualChunks as a function: still produces a vendor chunk (compat shim)
  INFO runtime warning for the deprecated function form: NONE emitted in 8.4.4 (deprecation is only a type-level @deprecated in rolldown's OutputOptions: "Please use output.codeSplitting instead"; ignored if codeSplitting is also set)
  INFO manualChunks(object) -> files= | warnings=["error: ✗ Build failed in 20ms"] | failure=Invalid value for "output.manualChunks": the object form is not supported. Use "output.codeSplitting.groups" instead. See https://rolldown.rs/in-depth/manual-code-splitting
  PASS manualChunks OBJECT form (Rollup style) is rejected by Rolldown with an explicit "use output.codeSplitting.groups" error  [Invalid value for "output.manualChunks": the object form is not supported. Use "output.cod]
  INFO rollupOptions alias (deprecated name) -> files=index-BBP4KGr0.js, lazy-KlgxjVYx.js, lazy2-CbIz1cF0.js, vendor-Dg8nh2wR.js | warnings=[]
  PASS build.rollupOptions is still accepted as an alias of build.rolldownOptions
RESULT h-chunking PASS
```

## i-fs-strict

```text
CHECK i-fs-strict: server.fs.strict blocks outside-root reads; extended mode
The request id "/etc/passwd" is outside of Vite serving allow list.
The request id "/home/azureuser/public_docs/docs/vite/validation/checks/shared/not-imported.ts?raw" is outside of Vite serving allow list.
The request id "/home/azureuser/public_docs/docs/vite/validation/checks/shared/not-imported.ts" is outside of Vite serving allow list.
The request id "/home/azureuser/public_docs/docs/vite/validation/checks/fixture/.env" is outside of Vite serving allow list.
  INFO default strict: /@fs/etc/passwd=403, outside ?raw=403, outside plain=403, inside=200, .env=403
  PASS strict (default): curl /@fs/etc/passwd -> 403  [ <body> <h1>403 Restricted</h1> <p>The request id &quot;/etc/pas]
  PASS strict (default): file outside root and outside allow list -> 403
  PASS strict (default): file inside the root -> 200
  PASS strict (default): server.fs.deny blocks .env even inside root -> 403
  PASS path traversal /src/../../../etc/passwd does not leak (no 200)
  INFO strict:false: /@fs/etc/passwd=200 (starts with: "root:x:0:0:root:/roo"), outside plain=200
  PASS strict:false: /@fs/etc/passwd -> 200 (this is why strict must stay on when the server is exposed)
The request id "/home/azureuser/public_docs/docs/vite/validation/checks/shared/not-imported.ts" is outside of Vite serving allow list.
The request id "/home/azureuser/public_docs/docs/vite/validation/checks/shared/not-imported.ts" is outside of Vite serving allow list.
  INFO strict:true -> programmatic transformRequest(outside)={"ok":false,"err":"Failed to load url /home/azureuser/public_docs/docs/vite/validation/checks/shared/not-imported.ts (resolved id: /home/azureuser/public_docs/docs/vite/validation/checks/shared/not-imported.ts). Does the file exist?"} http=403
  INFO strict:'extended' -> programmatic transformRequest(outside)={"ok":false,"err":"Denied ID /home/azureuser/public_docs/docs/vite/validation/checks/shared/not-imported.ts"} http=403
  PASS 'extended': programmatic transformRequest(outside) is rejected up front with "Denied ID <path>" (checked before any plugin load hook)  [Denied ID /home/azureuser/public_docs/docs/vite/validation/c]
  PASS strict:true: same call fails later with the generic 'Failed to load url' (no up-front id check)  [Failed to load url /home/azureuser/public_docs/docs/vite/val]
  PASS 'extended' still returns 403 over HTTP for the outside file
  INFO NOTE: 'extended' = also run the allow-list check on every module id before plugin load hooks (vite/dist/node/chunks/node.js: isServerAccessDeniedForTransform, safeModulePaths); plain HTTP requests behave the same as strict:true
RESULT i-fs-strict PASS
```

## j-environment-api

```text
CHECK j-environment-api: Environment API: environments + module runner
  INFO environment names: client, ssr, edge
  PASS client, ssr and custom edge environments exist
  PASS client is NOT runnable (code goes to the browser); ssr and edge are runnable
  PASS per-environment config: resolve.conditions differ  [edge=["edge-light","worker"] ssr=["module","node","development|production"]]
  PASS every environment has its own module graph instance
  INFO ssr module -> {"ssr":true,"name":"ssr","counter":1} ; edge module -> {"ssr":true,"name":"edge","counter":2}
  PASS runner.import() executed TS in the Node process with import.meta.env.SSR === true
  PASS per-environment define applied: ssr -> "ssr", edge -> "edge"
  PASS same file = two independent module instances (state is not shared between environments)
  PASS importing again in the same runner returns the cached instance
  PASS legacy server.ssrLoadModule still works in 8.4.4
  INFO captured while calling ssrLoadModule with future.removeSsrLoadModule:'warn': "[vite future] The `server.ssrLoadModule` is replaced with Environment Runner.\n  ├─── https://vite.dev/changes/ssr-using-modulerunner\n  └ at file:///home/azureuser/public_docs/docs/vite/validation/chec"
  PASS future.removeSsrLoadModule:'warn' prints a message saying ssrLoadModule is replaced with the Environment Runner
RESULT j-environment-api PASS
```

## k-target-minify

```text
CHECK k-target-minify: default build.target / minifier and what they output
  INFO client build.minify="oxc" target=["chrome111","edge111","firefox114","safari16.4","ios16.4"] cssMinify=true
  PASS default client minifier is 'oxc' (not esbuild/terser)
  PASS default build.target 'baseline-widely-available' is resolved to a concrete browser list  [["chrome111","edge111","firefox114","safari16.4","ios16.4"]]
  PASS SSR builds are NOT minified by default (readable multi-line output)  [19 lines]
  INFO default (minified, 315 B):
    import{createElement as e}from"react";import{jsx as t,jsxs as n}from"react/jsx-runtime";(class e{static#e=0;static{e.#e+=1}static get count(){return e.#e}}),e(function({items:e}){let r=e[0]?.label??`none`;return n(`ul`,{children:[e.map(e=>t(`li`,{children:e.label},e.id)),t(`li`,{children:r})]})},{items:[{id:1}]});
  INFO minify:false, default target:
    import { createElement } from "react";
    import { jsx, jsxs } from "react/jsx-runtime";
    // fixture/src/jsx.tsx
    function App({ items }) {
    	const first = items[0]?.label ?? "none";
    	return /* @__PURE__ */ jsxs("ul", { children: [items.map((i) => /* @__PURE__ */ jsx("li", { children: i.label }, i.id)), /* @__PURE__ */ jsx("li", { children: first })] });
    }
    (class Counter {
    	static #count = 0;
    	static {
    		Counter.#count += 1;
    	}
    	static get count() {
    		return Counter.#count;
    	}
    });
    createElement(App, { items: [{ id: 1 }] });
  PASS TypeScript types are stripped
  PASS JSX is compiled by Oxc to the automatic runtime (react/jsx-runtime import, jsx()/jsxs() calls, no React.createElement for JSX)
  PASS default target keeps ?. and ?? untouched (baseline-widely-available supports them)
  PASS default target keeps the class static block
  PASS with target 'es2015' optional chaining / nullish coalescing are lowered (no ?. / ??)  [	var _items$0$label, _items$;]
  INFO es2015 output (excerpt):
    import { createElement } from "react";
    import { jsx, jsxs } from "react/jsx-runtime";
    // fixture/src/jsx.tsx
    function App({ items }) {
    	var _items$0$label, _items$;
    	const first = (_items$0$label = (_items$ = items[0]) === null || _items$ === void 0 ? void 0 : _items$.label) !== null && _items$0$label !== void 0 ? _items$0$label : "none";
    	return /* @__PURE__ */ jsxs("ul", { children: [items.map((i) => /* @__PURE__ */ jsx("li", { children: i.label }, i.id)), /* @__PURE__ */ jsx("li", { children: first })] });
    }
    var _count = { _: 0 };
    _count._ = _count._ + 1;
    createElement(App, { items: [{ id: 1 }] });
  PASS minified output is smaller than unminified  [315 < 524]
RESULT k-target-minify PASS
```
