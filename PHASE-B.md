# Aqua · Phase B
Desktop review build · December 13, 2026

## What's included

Aqua Core keeps the continuous 130-node map. The API Network inspector now starts closed so its provider node stays clickable. Agent Center, Libraries and Project files occupy slots 03–05. Five slots remain reserved. Headquarters remains desktop-only.

The original research ZIP contains 61 roles, eight application candidates, 207 tools or standards, seven models and 69 frameworks. All 352 distinct IDs and their fields were checked against the department tables. Creation has 28 table rows, consistent with the CSV and index despite its introductory count of 30. The Specialist library groups roles and applications. The Integration library contains frameworks. The original type is preserved on each entry. The eight application records include proposed comparison trials. Research priority and licensing information come from the supplied catalog and require verification before adoption.

Agency Agents adds a separate read-only index of 283 named profiles from 18 divisions, including Agents Orchestrator. It includes descriptions and source references. This is a roster of possible roles. Nothing runs, delegates or obtains permissions through the catalog.

## Data boundaries

Files are versioned in a new local IndexedDB store. Each read verifies SHA-256. Project names organize files within the same browser origin and provide no authentication, encryption or user isolation. There is no upload, cross-device sync or migration of existing files. Save a copy outside the browser before deleting or clearing site data.

Chat routing is unchanged. Provider timing measures transport and JSON decoding, including failed attempts, only for ordinary non-temporary Chat requests. A received response does not establish that the answer is correct. The tab-local log is cleared on reload. The API architecture view and worker runtime remain separate. Worker status, costs, quotas, tool operations and server health are unknown.

If the settings write fails, Aqua reports the failure and keeps the history opt-out for that page session. A reload cannot recover a preference the browser refused to save. This narrow change does not resolve cross-tab deletion races, credential storage, fallback consent, document extraction coverage or the reported iPhone PDF issue.

## Files changed since Phase A

- map.js and lab.css reuse the painted network for short pans. A drag test measures the displacement of both the hub and a route endpoint.
- index.html, lab.js, lab-source.js, center.js and center.css integrate navigation, rosters, libraries and observed Chat API attempts.
- project-files.js stores versioned local files. app.js, providers.js and settings.js add the request observer and failed-write handling.
- catalog/ contains the original supplied ZIP, reproducible import scripts, generated indexes and upstream license.
- tests/browser.py updates the navigation count and waits for rendered states. tests/catalog.cjs, tests/center.py, tests/file-safety.py and tests/observations.py cover the new behavior.
- README.md and RELEASE.md document launch, source and boundaries. Existing attachment, Markdown, map, office and vendor files are unchanged.

## Next decision

Phase C would introduce a separate private backend, durable execution history, real permissions and recovery. A first local trial should prove one interrupted and resumed workflow with network access denied. This distribution has no worker runtime, hosted service, deployment or billing integration.
