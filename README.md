# PressLens

**Measuring the options defenders remove.**

Fadi Haddad · Analytics Cup 2.0 · SkillCorner football tracking

## Research question

How can we quantify defensive contributions before an interception, tackle or recorded pressure occurs? Defenders can remove passing options through positioning, coordinated coverage and movement. PressLens measures that restriction continuously wherever tracking and possession evidence support it, and evaluates individual contributions relative to modeled opportunities.

## Method

PressLens constructs eligible passing trajectories from ball origins, receiver positions and movement, possession context and offside conventions. Frozen physical models assess defender reachability using acceleration and speed constraints, empirical movement envelopes and response delay. Routes restricted collectively across four physical assumptions are allocated among contributing defenders, avoiding full duplicate credit. Holding position can generate suppression without active pressing.

Mechanical valuation treats constructed trajectories equally; danger-weighted valuation emphasizes modeled attacking value. The frameworks remain distinct:

- **Actual Pressing Points (APP):** attributed restriction of generated options.
- **Expected Pressing Points (EPP):** frozen expectation conditional on modeled spatial and tactical opportunities.
- **Suppression Above Expected (SAE):** APP minus EPP.

Historical, anticipatory and spatial channels represent different origin evidence. Moving-ball measurements remain a separate comparator. Qualified consecutive observations are integrated trapezoidally; cumulative contributions (PP·s) and exposure-adjusted intensity (PP) are reported separately. Unsupported observations remain unavailable, not zero.

Robust Interception Reachability (RIR) describes the proportion of eligible trajectories the same defender can reach under all four frozen physical assumptions. Multiple-origin channels retain their original origin weights. RIR is a diagnostic, not an interception probability or an additive APP component. Collective restriction can exist without any single individually robust defender.

![Conceptual illustration of suppression and attribution](figures/method.svg)

*Figure 1. Synthetic illustration of route restriction and the three primary measures; not a match observation.*

## Evaluation

Frozen historical inference across four matches excluded from declared fitting populations produced 28,316 mechanical and 14,287 danger-weighted qualified frames. Equal-match individual MAE was 2.165 and 2.960 PP, compared with development averages of 2.155 and 2.986 PP. Prior research exposure limits independence. The separately inspected repeat holdout is not pooled into these results. These errors measure prediction of computed APP, not tactical ground truth.

![Historical prediction error and contextual calibration](figures/evaluation.svg)

*Figure 2. Native-support error and selected common-support calibration diagnostics. The two frameworks predict distinct targets.*

On 14,146 shared context-consistent historical frames, exposure-weighted player SAE rankings had mean within-match Spearman agreement of 0.810. Contextual calibration remains imperfect; midfield slopes were 0.507 mechanical and 0.481 danger-weighted. A phase-aware mechanical comparator showed only a small average MAE improvement over the phase-free alternative, with adverse results in three of four matches.

A subsequent bounded restraint audit found positive mechanical APP in 260 of 357 low-movement observations. In one fixed-route counterfactual, observed movement improved collective mechanical suppression by 0.74 PP but reduced danger-weighted suppression by 8.59 PP relative to holding position. Such comparisons are model-implied, not causal or proof of tactical error. APP does not explicitly deduct the signed consequences of overextension.

An archived development census found 384,092 mechanical and 341,905 danger-weighted primary observations among 563,111 observable frames. Targeted examination of 3,435 phase-covered mechanical gaps and 93 rejected evaluation candidates identified no additional qualified frames under frozen rules. Geometry-only fallback showed potential for some historical danger abstentions, but compatible expected valuation was not qualified. Coverage is conditional, not unrestricted match-time continuity.

## Application

PressLens links three interfaces: a tactical Match Viewer, Player Analytics and Team Analytics. Both frameworks remain visible together. Users can examine player contributions, comparative defensive profiles, collective outperformance, defensive phases and exposure-aware rankings. Team exposure counts each qualified defending interval once rather than summing individual playing time. Native and matched support distinguish coverage differences.

The catalogue comprises 13 development matches, five historical-only evaluation/repeat-holdout matches and two playback-only matches. The authenticated active registries contain 420,057 mechanical and 359,848 danger-weighted primary frames. The 1,024-frame historical archive difference reconciles at count level to context exclusions; frame-key parity is not established.

## Reproduction and limitations

The historical implementation uses Python, NumPy, pandas, SciPy and C++17. The pinned environment (Python 3.13.5, NumPy 2.3.5, pandas 2.2.3, SciPy 1.17.0) was freshly installed on macOS. A 160-observation historical sample reproduced across Linux and macOS within 1e-10 PP. Private application restoration has also been tested; the latest polished release has a verified private archive and authenticated source capture, and its separate archive restoration passed HTTP verification.

Run `python tools/demo_public.py` after installing NumPy and a C++17 compiler (see [quickstart](docs/Public_Demo.md)). Synthetic inputs exercise original kernels and illustrative expectation coefficients, not match reproduction. Obtain authorized SkillCorner inputs separately. Competition data must not be committed. Full public raw-to-application regeneration is not yet demonstrated; authenticated private frozen assets and archived development populations are required, and fresh anticipatory inference lacks the original fitted confidence model. No claim of global model optimality, causal validity or complete coverage is made.

The open-source direction is a reusable physical route-restriction and attribution library with explicit eligibility, uncertainty, valuation and exposure interfaces, allowing analysts to extend the method without relying on the dashboard.

Data attribution: SkillCorner, Analytics Cup football dataset.

## Practical validity and qualification

Exploratory matched-support analysis found no significant team-level outcome associations. In 11 development matches, 749 lagged player-possession landmarks qualified; joint APP reduced held-match shot prediction MSE by 2.6% and 5.4% at five and ten seconds (174 and 108 complete cases). Two favourable five-second danger coefficients were nominally significant but not after multiplicity correction. EPV and possession-change findings were inconclusive; independent outcome validation remains outstanding. See [all practical results](docs/Practical_Validation.md).

Scoped D4 deployment and historical fitting passed owner-approved numerical standards ([D4 reproduction](docs/D4_Reproduction.md)). Private restoration passed 72 HTTP checks; UX, 13 development matches and 1,530 native leaderboard comparisons passed scoped browser qualification ([details](docs/Browser_Qualification.md)). Full historical browser and raw regeneration remain incomplete. Original contributions are MIT-licensed; aggregate disclosure is owner-authorized, subject to third-party terms.
