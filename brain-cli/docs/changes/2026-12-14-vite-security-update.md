# Vite security update, 2026-12-14

Claude Sonnet 5.5, 2026-12-14: moved Vite to a patched release for GHSA-p4f5-76q4-ffq7 (CVE-2026-140097, critical, exploited in the wild, CISA KEV 2026-12-11).

## What changed
- `vite`: 8.0.14 -> 8.4.3 (same major line).
- `vitest`: 4.1.7 -> 4.1.12 (patched `@vitest/mocker` for GHSA-82fw-gwwq-j7x9 and GHSA-qxg6-89mg-rqv8 where this project is on vitest 4.x).
- Files: `package-lock.json`.


## Why
CVE-2026-140097 lets an unauthenticated network request run code on a machine whose Vite dev server is exposed with `--host` or `server.host`. Vite only runs here as a dev or test tool (through vitest); production builds do not ship it. This project does not expose the dev server to the network, so the real exposure was low, but the old versions sit in the affected range.

## Prior behavior
Lockfile pinned vite 8.0.14 (affected range). Nothing else in source changed.
