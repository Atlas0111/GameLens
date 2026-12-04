# Cloudflare Pages deployment readiness (F06 open)

Target remains a Pages Direct Upload project, with static files only. Do not connect automatic Git deployment or upload any candidate output while production_release is false. No credentials, project name or public URL are assumed.

## Build-only check
- From frontend/, use Node 22.16.0 and npm ci --ignore-scripts --no-audit --no-fund, then npm run build.
- Vite checks the rendered production module allowlist; private data views and their analytical model modules must not be emitted. A second check validates dist's exact file types, security headers, entry references, absence of source maps and known private markers, and a 1 MB design-only size budget. The printed digest identifies the checked set, not a release approval.
- Only frontend/dist/ may ever be considered for upload. Never upload repository root, build/, raw JSON, evidence, source maps, .env, PBIX or a private preview. No deployment or artifact upload is part of this PR.
- Pages SPA behavior uses the absence of top-level 404.html: nested design routes load index.html, then client routing handles unknown paths. Verify deployed behavior after authorization; unknown routes may be HTTP 200 with a client not-found screen. The _headers file applies security policy to static responses; no Pages Functions, iframes or external network calls are enabled.

## Before first deployment
1. Close or formally revise F01–F08 with owner signoff; production_release must be explicitly approved. Review final public asset contents and provenance, suppression where applicable, and browser runtime.
2. Confirm the actual Cloudflare account and existing Direct Upload project, production branch, access policy and deployment environment approval. Use narrowly scoped Pages deployment credentials, stored only as secrets. Never deploy from PR jobs or untrusted branches.
3. Keep release.yml failing closed until a separately reviewed release PR implements protected, commit-bound authorization and deploys only the verified output with a reviewed pinned Wrangler version. The current blueprint deliberately contains no live upload command or credentials.
4. After authorized deployment, verify /, /domains/m01, /cases/c03, /power-bi, unknown and local-only routes, CSP/security headers, no exposed private data, mobile/keyboard behavior, and rollback. A static guard is not a penetration test or runtime validation.

Official references: https://developers.cloudflare.com/pages/get-started/direct-upload/ ; https://developers.cloudflare.com/pages/configuration/serving-pages/ ; https://developers.cloudflare.com/pages/configuration/headers/

See `docs/RELEASE_CANDIDATE_MANIFEST.md` for commit-bound review manifests and rollback rehearsal requirements. Deployment is still disabled.
