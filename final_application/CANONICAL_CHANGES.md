# R21B source and adapter

The approved viewer is 67,118,416 bytes with SHA-256 `ca3be2169f3c06d3c26234890cc92bf90c3422d260d5b71111ffe17f60306201`. The local R1 copy, R21B continuation ZIP member, and R4.4C.2 ZIP manifest agree on the digest. The release serves its own read-only copy directly for 1899585.

## Source inventory

| Canonical input | Data consumed by the viewer |
| --- | --- |
| `pl-full-payload` | Base64-gzip match header, match-keyed mechanical channel choices, archived registry rows, early legacy tracking overlays, period clocks, action records, and packed tracking coordinates. |
| Inline startup | Fixed row count, original match mechanical auxiliary contribution arrays, and diagnostic typed-array metadata and bytes. |
| Core script literals | Original roster observations and first/last sighting windows, roles, team identities, score records, defensive phase intervals, archived blocker counts, and representative passing-lane evidence. |
| `data`, `provenance-json`, `action-flags-json`, `pl-owner-actions` | Per-period frame clocks; provider event relationships, endpoints, context intervals, and outcome tags; action-level identity, supplementary details and restarts. |
| `pl-term-data` | Model terms for supported expected-suppression drilldowns, keyed by frame, framework and player. |

The core retains pitch rendering, ball/carrier labels, selection and multiselect, frame slider and exact-frame seek, period and clock readouts, keyboard playback, action-only playback, event looping, live-follow, grouped action filters, team selection, both suppression charts and their pan/zoom/readouts, APP/EPP/SAE current and cumulative tables, rolling ranks, phase filtering, pitch overlays in the selected-player explanation, and actual/expected profiles. The landing page provides match selection.

## Changes for the additional matches

- The byte-identical CSS blocks, display controller, keyboard script, HTML controls, and core renderers are reused directly. The adapter replaces the original embedded payloads and startup block. It loads the selected match from authenticated archived R4.4C.2 registries and tracking, with compact match context prepared from the provider files.
- The shared core reads roles, score progression, teams, observed rosters, provider phase intervals and passing-lane diagnostics from that match payload. Two labels tied to specific original-match frames are scoped to the reference match. The footer displays the selected match’s tracking count. The danger-weighted status distinguishes a frozen measurement from its optional detailed valuation diagnostics. Provider restart observations and reconstructed delivery clips keep distinct labels in the existing action card.
- The two frameworks use their own incoming certified edges. The unified channel lookup only merges channel keys after checking that the frameworks agree where both have support. The derived core omits unused per-channel prefix buffers and computes the same cumulative and rolling values from the two unified certified registries.
- Archived R22.6 diagnostic exports contribute context only where tracking keys, channel, defending team, player identities and frozen PP reconcile. Passing-lane distance is checked against the archived segment and defender geometry before rendering. The explanation panel displays the verified R4.4C.2 route and expected-model sample records alongside the existing profile. Unavailable records remain unavailable.
- Additional-match links open the qualified multi-match Player Analytics Dashboard with match, period, frame, framework and selected players. Return links resolve back to the canonical viewer at that context. The original dashboard and viewer still use their original links and hashes.

## Limits

Full computational term arrays and exact mechanism attribution are unavailable outside the supported archive sample and verified diagnostic fields. For the added matches, the term-level drilldown has three spatial samples per match when present in the R4.4C.2 index. Lane displays show archived representative geometry. Aggregate comparisons use the certified 10 Hz integration edges with unsupported intervals excluded. Temporal availability can differ by framework. The release preserves archived scientific identity discrepancies even when the roster display can use provider metadata. An uncertain lineup change is bracketed by the observed lineups.

This bundle is a private retrospective viewer release. It depends on authenticated archived measurements at build time and makes no claim of complete raw-to-measurement regeneration.
