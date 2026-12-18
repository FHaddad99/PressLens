# Private PressLens R21B acceptance

Chromium 129.0.6668.101 ran on the local HTTP site. All 13 development matches are available.

| Match | Keyed tracking frames | Tracking identities | Qualification |
| --- | ---: | ---: | --- |
| 1899585 | 60,511 | 30 | Original HTTP / visual comparison |
| 1953632 | 59,231 | 31 | Qualified in Chromium · 31,870 diagnostic frames |
| 1959846 | 58,532 | 30 | Qualified in Chromium · 29,353 diagnostic frames |
| 1986691 | 59,071 | 32 | Qualified in Chromium · 29,934 diagnostic frames |
| 1996436 | 60,261 | 31 | Qualified in Chromium · 26,802 diagnostic frames |
| 2006229 | 59,251 | 32 | Qualified in Chromium · 31,914 diagnostic frames |
| 2006363 | 59,072 | 32 | Qualified in Chromium · 31,858 diagnostic frames |
| 2007448 | 58,062 | 29 | Qualified in Chromium · 28,601 diagnostic frames |
| 2011166 | 59,292 | 32 | Qualified in Chromium · 26,488 diagnostic frames |
| 2013725 | 56,792 | 30 | Qualified in Chromium · 30,036 diagnostic frames |
| 2015213 | 59,902 | 32 | Qualified in Chromium · 29,921 diagnostic frames |
| 2016236 | 60,042 | 32 | Qualified in Chromium · 31,844 diagnostic frames |
| 2017461 | 58,452 | 32 | Qualified in Chromium · 27,135 diagnostic frames |

The original 1899585 viewer matched the authenticated reference pixel-for-pixel at 1600 × 2388 in the initial, expected-profile, actual-profile, and selected-action states. The screenshots are in the evidence folder.

- Maximum instantaneous APP/EPP/SAE difference was 0 PP.
- Maximum two-second rolling difference was 1.36e-11 PP.
- Maximum cumulative difference was 0 PP·s.
- Maximum independent difference against the published match totals was 7.18e-10 in PP·s or exposure seconds.

The pilot verified 59,231 keyed source frames and 31 archived tracking identities. The tracked roster and its original measurement attribution are recorded with the provider team mapping in the pilot qualification JSON.

The additional viewers passed HTTP loading, play/pause, Space, exact-frame seeking, score/clock, roster, grouped actions, dual charts, player selection, archived explanation samples and the dashboard round trip. Each browser report records its checks and numerical errors.

The release uses archived scientific support and sample-qualified explanations. See CANONICAL_CHANGES.md for availability limits and source changes. Safari was outside this verification run.
