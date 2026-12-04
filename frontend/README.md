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

## Local private dashboard preview

After generating and validating the existing isolated pilot export (`python publishing/export_pilot.py` from the repository root), run `python publishing/export_local_preview.py`. The command refuses stale evidence or an existing output and writes only ignored `build/phase0c/private_presentation_preview.json`. Start Vite bound to localhost and visit `/local-preview`; select that file. The route is development-only and restricted to loopback hostnames. The public design catalog never imports the preview JSON. The browser validates schema and slice coverage, not authenticity; do not serve the dev server publicly. KPI cards, ECharts daily trends, retention heatmap, exact period and region/market/platform filters, and table alternatives are candidates. ECharts 5.6.0 is pinned provisionally; npm lock, full build and browser test still required. No new CI artifact or simulation. No revenue bridge yet (separate case evidence contract needed).

If dependencies change, the same frontend CI gate resolves a candidate lock from the existing lockfile, emits it to logs, runs the build, and fails until the revised lock is committed. This avoids an npm ci mismatch without silently accepting an unreviewed dependency change.

## Local case charts

After running the existing data/design validation with final advanced analytics review, run `python scripts/export_local_case_charts.py` at the repository root. Select the generated ignored `build/phase0c/private_case_charts.json` at `/local-case-preview` on a loopback Vite development server. This development-only route renders SVG waterfall, Kaplan–Meier steps, ordered FTUE completion and separate experiment interval plots plus tables. No fake findings, no public case data. The exporter checks the existing delivery digest; browser checks are structural, not authentication. No added npm dependency, runner, artifact or simulation.

The v2 local case export adds C04 matched windows, C05 currency stress, C06 mature D90 ROAS and budget stress, C07 reliability/coverage and C08 matched MAE comparisons. Separate metric units and exact slices; no public release or model promotion. Existing v1 exports still display C01–C03 and M12. Regenerate the ignored local export after removing the previous file. No new dependencies or CI artifacts.

The existing design job runs `python scripts/export_local_case_charts.py --verify` against its validated analytical evidence. It passes the private bundle to Node over stdin and checks converted panel counts and finite/null values without creating preview files or changing artifact storage. This tests data transformation, not browser rendering.

## Case and domain navigation

The design catalog now exposes explicitly allowlisted registry methods, decision standards, validation criteria and metric IDs (not observations). Local development links target selected case charts or the three existing pilot dashboard scopes (M01, M02, M05). M12 has its own experimental evidence scope. Other domains link related private case previews; that is not full dashboard coverage. Invalid or duplicate scope parameters are rejected; input files remain in memory and must be selected again after route navigation. File read races are ignored. Production builds retain design-only pages and no local-preview links. No new dependency or artifact.

## Twelve-domain metric snapshots

Run `python scripts/export_domain_snapshot.py` after existing validated CI evidence is available locally. Select the ignored `build/phase0c/private_domain_snapshot.json` at `/local-domain-snapshot?domain=M01` (all M01–M12 supported). Uses the full registered metric partition and fixed integrated SQL vintage; forecast/experiment values remain in their separate chart contexts. Observed zero, undefined, separate and unexecuted states are distinct. Known monetary inputs display USD and confirmed ratios display percentages; remaining numeric values retain source units. The design job verifies against existing evidence over stdin without creating artifacts. No public release, segmentation or browser validation implied.

## Metric display dictionary

All 119 registry IDs have explicit presentation-unit metadata. Integrated SQL monetary outputs are converted from minor USD units once; fractions are shown as percentages, ROAS and source/sink ratios as multiples, durations in defined units. Context-specific forecast/experiment estimands are not converted without a target-specific definition. Search, evidence-state filters and independent-comparison filters change table visibility only, never metric populations or KPI values. Definition, mart, aggregation and registry version are available per metric. No added dependency or artifact.

## Unified private analytics workspace

Run `python scripts/export_workspace.py` from the repository root with existing complete validated evidence. Load the ignored `build/phase0c/private_workspace.json` at `/local-workspace?domain=M01` on a loopback development server. One file supports all twelve domain views and their registered linked case charts, retaining distinct analysis contexts. The export reuses validated builders and records source fingerprints; browser validation is structural, not authentication. Domain and case selection stay in memory, without reloading the source file. Existing standalone previews remain available. The design job verifies the combined payload over stdin without new artifacts. Production has no workspace data or route access. Full browser runtime remains to be verified.

Power BI Showcase now displays the candidate model and four-page blueprint; see `bi/native/ASSEMBLY.md`. Typed M queries, single-direction dimensions, exact-slice DAX and Python reference reconciliation are implemented. Desktop execution and public approval remain pending; no PBIX, screenshots or embed.

Case chart v3 adds reconciled mutually exclusive D1 outcomes, distinct-denominator product KPIs and attempt-weighted level/version diagnostics. Existing v1/v2 case exports remain supported. Native Product Analytics supplement is a separate integrated evidence file and must not be joined to the pilot facts. Desktop execution pending.

## Responsive navigation and chart presentation

Search the domain/case catalog by ID, title, decision text or metric ID. Compact screens use a keyboard-accessible menu, with local-only links still restricted to the development environment. Chart and table layout adapts to narrow widths, and the pilot ECharts instance is retained across option updates. Search only filters design metadata; no data recomputation. Browser viewport and keyboard checks remain required; no native runtime or release approval.

## Production build isolation

`npm run build` now inspects the rendered Vite module graph and checks the final static output. Only explicit design modules, React runtime and compiled HTML/CSS/JS plus the exact Pages security headers are allowed. The verifier prints counts and a manifest digest, creates no artifact, and rejects private payload markers and source maps. See `docs/CLOUDFLARE_PAGES_READINESS.md`. Release remains blocked; no deploy has been performed.
