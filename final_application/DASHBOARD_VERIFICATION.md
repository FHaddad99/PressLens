# PressLens R21B dashboard acceptance

The original R21B Player Analytics prototype is preserved at the reference route. The authenticated source is `~/Downloads/PressLens_Release_R1/reference_app/PressLens_R21B_Player_Analytics.html` (205,219 bytes) with SHA-256 `b9574dc972e078bd8f493549b740ac94380ee45ca4311ef01aae24af91560afd`.

## Browser verification

Chromium 129.0.6668.101 ran against the actual local HTTP application. Verified the existing match selector, all 13 canonical viewer loads, playback, and top-left keyboard Home links. Also verified dashboard Home, framework and support changes, phase/team/role/exposure filters, sorting, reset, chart keyboard selection, multi-appearance player aggregation, numeric zero at display precision, missing coverage, action replay, computational evidence links, stable player and frame restoration, and browser forward navigation.

Each of the 13 match leaderboards defaults to descending Average SAE both on direct entry and when switching matches. Choosing another ranking metric remains available within the current match.

Verified the Comparative Defensive Profile across all 13 matches, both frameworks, matched phase filters, pooled appearances, a peer percentile, metric details, and the mobile layout. Interception reachability is unavailable where the archive has no verified trajectory denominator.

The original-match comparison had seven pixel-identical component captures in each of two states. The captures covered the summary, leaderboard, both scatterplots, selected player profile, positional benchmark and phase chart. The full-page differences include the Home, scope, replay and Comparative Defensive Profile controls and the footer.

## Scientific reconciliation

- 216 player identities and 402 player-match appearances. 94 players appeared in more than one match.
- 7,665 native rows and 7,654 matched rows. The paired population contains 318,568 certified edges.
- Maximum native and matched integrated differences were 0 and 0 PP·s. Maximum differences against the separately published totals and the original dashboard were 1.29e-10 and 8.09e-11 in PP·s or certified seconds.
- 1,778 archived tactical replays reconciled within 1.85e-13 PP·s. The maximum instantaneous discrepancy in 36 archived computational examples was 5.33e-15 PP.

- Comparative profile exposure reconciled exactly for every dashboard row. The largest expected PP difference was 1.29e-10 PP·s.

The archive supplies sample-specific explanations, and some players or phases have no qualified evidence. The R4.4C.2 release withholds tactical sequences for 2011166. Browser verification used Chromium.

## Launch

`./launch_presslens.sh` opens the existing match selector at `http://127.0.0.1:8766/`. The prior private acceptance release remains the rollback checkpoint.
