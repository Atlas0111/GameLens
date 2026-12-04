# GameLens web design preview

React + TypeScript + Vite candidate shell. 12 domain routes, 8 case routes, overview, methodology and Power BI Showcase. Generated allowlisted design catalog from contracts only. No private evidence, live iframe, public results or invented charts.

Node >=22.12. Initial version ranges are provisional; resolve and review package-lock.json before a reproducible build or release. Run locally:

```sh
cd frontend
npm run test:catalog
npm install --package-lock-only
npm ci
npm run build
npm run dev
```

Catalog tests use built-in Node only. Browser routing uses normal anchors and path URLs; hosting must provide SPA fallback for direct navigation. Runtime/build and accessibility validation are outstanding. ECharts is deferred until reviewed chart contracts are ready. No changes to existing CI workload, no build artifacts uploaded, release remains blocked.

CI preflight builds only PRs changing frontend files. If the reviewed lock is absent, it resolves a candidate lock, emits its JSON chunks into job logs (no artifact), attempts the build, and deliberately fails until the lock is committed. Normal backend PRs do not install npm dependencies. Production release remains blocked.
