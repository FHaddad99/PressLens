# Exploratory practical defensive validity (R69F32V and V2)

December 17, 2026. Frozen R66V6 measurements; no recalibration or production changes. These retrospective studies are not confirmatory tests. All tested outcome/specification results are retained below. Publication of aggregate results is subject to final disclosure clearance.

## Team-match associations

Native and common-support suppression were compared against whole-match goals, shots, shots per 100 opposing player possessions, mean opposing end EPV and mean opposing EPV change. Pearson and Spearman correlations and paired within-match centered correlations with two-sided Monte Carlo sign-flip p-values are reported. Negative associations with adverse outcomes are favourable. Exposure mismatch, repeated teams and exchangeability assumptions limit interpretation. EPV is not xG or xT and may share inputs with danger weighting.

### matched_all

| Metric / outcome | n | Pearson | Spearman | Paired matches | Within-match r | p |
|---|---:|---:|---:|---:|---:|---:|
| mechanical_APP / goals_against | 36 | 0.2390 | 0.2702 | 18 | 0.2551 | 0.2776 |
| mechanical_APP / shots_against | 24 | 0.1805 | 0.1911 | 12 | 0.0366 | 0.8751 |
| mechanical_APP / shots_per_100_player_possessions | 24 | 0.3865 | 0.3661 | 12 | 0.2143 | 0.4941 |
| mechanical_APP / possession_epv_for_end_mean | 22 | 0.3610 | 0.3213 | 11 | 0.2416 | 0.7977 |
| mechanical_APP / possession_epv_delta_for_mean | 22 | 0.2461 | 0.0356 | 11 | -0.5601 | 0.1747 |
| mechanical_SAE / goals_against | 36 | 0.2571 | 0.2895 | 18 | 0.2204 | 0.3708 |
| mechanical_SAE / shots_against | 24 | -0.0525 | -0.0394 | 12 | -0.1658 | 0.5470 |
| mechanical_SAE / shots_per_100_player_possessions | 24 | 0.1015 | 0.0974 | 12 | 0.0183 | 0.9401 |
| mechanical_SAE / possession_epv_for_end_mean | 22 | 0.0567 | 0.0604 | 11 | 0.0629 | 0.9152 |
| mechanical_SAE / possession_epv_delta_for_mean | 22 | 0.0612 | -0.0548 | 11 | -0.6011 | 0.1638 |
| danger_APP / goals_against | 36 | 0.0850 | 0.0195 | 18 | -0.0257 | 0.9147 |
| danger_APP / shots_against | 24 | -0.2377 | -0.3048 | 12 | -0.3169 | 0.1181 |
| danger_APP / shots_per_100_player_possessions | 24 | -0.0405 | -0.1435 | 12 | -0.1160 | 0.6256 |
| danger_APP / possession_epv_for_end_mean | 22 | -0.3469 | -0.3518 | 11 | -0.3760 | 0.0666 |
| danger_APP / possession_epv_delta_for_mean | 22 | 0.1375 | -0.0028 | 11 | -0.0671 | 0.8031 |
| danger_SAE / goals_against | 36 | 0.1443 | 0.1228 | 18 | -0.0561 | 0.7548 |
| danger_SAE / shots_against | 24 | -0.1405 | -0.1570 | 12 | -0.3254 | 0.2233 |
| danger_SAE / shots_per_100_player_possessions | 24 | 0.0726 | 0.0026 | 12 | -0.1164 | 0.6665 |
| danger_SAE / possession_epv_for_end_mean | 22 | -0.1382 | -0.1790 | 11 | -0.2484 | 0.2770 |
| danger_SAE / possession_epv_delta_for_mean | 22 | 0.2254 | 0.1621 | 11 | -0.0682 | 0.7634 |

### matched_development

| Metric / outcome | n | Pearson | Spearman | Paired matches | Within-match r | p |
|---|---:|---:|---:|---:|---:|---:|
| mechanical_APP / goals_against | 26 | 0.1888 | 0.2683 | 13 | 0.1277 | 0.5118 |
| mechanical_APP / shots_against | 24 | 0.1805 | 0.1911 | 12 | 0.0366 | 0.8751 |
| mechanical_APP / shots_per_100_player_possessions | 24 | 0.3865 | 0.3661 | 12 | 0.2143 | 0.4941 |
| mechanical_APP / possession_epv_for_end_mean | 22 | 0.3610 | 0.3213 | 11 | 0.2416 | 0.7977 |
| mechanical_APP / possession_epv_delta_for_mean | 22 | 0.2461 | 0.0356 | 11 | -0.5601 | 0.1747 |
| mechanical_SAE / goals_against | 26 | 0.2204 | 0.2901 | 13 | -0.0946 | 0.6671 |
| mechanical_SAE / shots_against | 24 | -0.0525 | -0.0394 | 12 | -0.1658 | 0.5470 |
| mechanical_SAE / shots_per_100_player_possessions | 24 | 0.1015 | 0.0974 | 12 | 0.0183 | 0.9401 |
| mechanical_SAE / possession_epv_for_end_mean | 22 | 0.0567 | 0.0604 | 11 | 0.0629 | 0.9152 |
| mechanical_SAE / possession_epv_delta_for_mean | 22 | 0.0612 | -0.0548 | 11 | -0.6011 | 0.1638 |
| danger_APP / goals_against | 26 | -0.1705 | -0.1639 | 13 | -0.4611 | 0.0621 |
| danger_APP / shots_against | 24 | -0.2377 | -0.3048 | 12 | -0.3169 | 0.1181 |
| danger_APP / shots_per_100_player_possessions | 24 | -0.0405 | -0.1435 | 12 | -0.1160 | 0.6256 |
| danger_APP / possession_epv_for_end_mean | 22 | -0.3469 | -0.3518 | 11 | -0.3760 | 0.0666 |
| danger_APP / possession_epv_delta_for_mean | 22 | 0.1375 | -0.0028 | 11 | -0.0671 | 0.8031 |
| danger_SAE / goals_against | 26 | -0.0499 | -0.0468 | 13 | -0.4176 | 0.0992 |
| danger_SAE / shots_against | 24 | -0.1405 | -0.1570 | 12 | -0.3254 | 0.2233 |
| danger_SAE / shots_per_100_player_possessions | 24 | 0.0726 | 0.0026 | 12 | -0.1164 | 0.6665 |
| danger_SAE / possession_epv_for_end_mean | 22 | -0.1382 | -0.1790 | 11 | -0.2484 | 0.2770 |
| danger_SAE / possession_epv_delta_for_mean | 22 | 0.2254 | 0.1621 | 11 | -0.0682 | 0.7634 |

### matched_evaluation

| Metric / outcome | n | Pearson | Spearman | Paired matches | Within-match r | p |
|---|---:|---:|---:|---:|---:|---:|
| mechanical_APP / goals_against | 8 | 0.3688 | 0.4980 | 4 | 0.2062 | 1.0000 |
| mechanical_APP / shots_against | 0 | NA | NA | 0 | NA | NA |
| mechanical_APP / shots_per_100_player_possessions | 0 | NA | NA | 0 | NA | NA |
| mechanical_APP / possession_epv_for_end_mean | 0 | NA | NA | 0 | NA | NA |
| mechanical_APP / possession_epv_delta_for_mean | 0 | NA | NA | 0 | NA | NA |
| mechanical_SAE / goals_against | 8 | 0.2096 | 0.2554 | 4 | 0.3608 | 0.7478 |
| mechanical_SAE / shots_against | 0 | NA | NA | 0 | NA | NA |
| mechanical_SAE / shots_per_100_player_possessions | 0 | NA | NA | 0 | NA | NA |
| mechanical_SAE / possession_epv_for_end_mean | 0 | NA | NA | 0 | NA | NA |
| mechanical_SAE / possession_epv_delta_for_mean | 0 | NA | NA | 0 | NA | NA |
| danger_APP / goals_against | 8 | 0.4444 | 0.3959 | 4 | 0.1582 | 1.0000 |
| danger_APP / shots_against | 0 | NA | NA | 0 | NA | NA |
| danger_APP / shots_per_100_player_possessions | 0 | NA | NA | 0 | NA | NA |
| danger_APP / possession_epv_for_end_mean | 0 | NA | NA | 0 | NA | NA |
| danger_APP / possession_epv_delta_for_mean | 0 | NA | NA | 0 | NA | NA |
| danger_SAE / goals_against | 8 | 0.2825 | 0.1788 | 4 | 0.0003 | 1.0000 |
| danger_SAE / shots_against | 0 | NA | NA | 0 | NA | NA |
| danger_SAE / shots_per_100_player_possessions | 0 | NA | NA | 0 | NA | NA |
| danger_SAE / possession_epv_for_end_mean | 0 | NA | NA | 0 | NA | NA |
| danger_SAE / possession_epv_delta_for_mean | 0 | NA | NA | 0 | NA | NA |

### matched_repeat

| Metric / outcome | n | Pearson | Spearman | Paired matches | Within-match r | p |
|---|---:|---:|---:|---:|---:|---:|
| mechanical_APP / goals_against | 2 | NA | NA | 1 | NA | NA |
| mechanical_APP / shots_against | 0 | NA | NA | 0 | NA | NA |
| mechanical_APP / shots_per_100_player_possessions | 0 | NA | NA | 0 | NA | NA |
| mechanical_APP / possession_epv_for_end_mean | 0 | NA | NA | 0 | NA | NA |
| mechanical_APP / possession_epv_delta_for_mean | 0 | NA | NA | 0 | NA | NA |
| mechanical_SAE / goals_against | 2 | NA | NA | 1 | NA | NA |
| mechanical_SAE / shots_against | 0 | NA | NA | 0 | NA | NA |
| mechanical_SAE / shots_per_100_player_possessions | 0 | NA | NA | 0 | NA | NA |
| mechanical_SAE / possession_epv_for_end_mean | 0 | NA | NA | 0 | NA | NA |
| mechanical_SAE / possession_epv_delta_for_mean | 0 | NA | NA | 0 | NA | NA |
| danger_APP / goals_against | 2 | NA | NA | 1 | NA | NA |
| danger_APP / shots_against | 0 | NA | NA | 0 | NA | NA |
| danger_APP / shots_per_100_player_possessions | 0 | NA | NA | 0 | NA | NA |
| danger_APP / possession_epv_for_end_mean | 0 | NA | NA | 0 | NA | NA |
| danger_APP / possession_epv_delta_for_mean | 0 | NA | NA | 0 | NA | NA |
| danger_SAE / goals_against | 2 | NA | NA | 1 | NA | NA |
| danger_SAE / shots_against | 0 | NA | NA | 0 | NA | NA |
| danger_SAE / shots_per_100_player_possessions | 0 | NA | NA | 0 | NA | NA |
| danger_SAE / possession_epv_for_end_mean | 0 | NA | NA | 0 | NA | NA |
| danger_SAE / possession_epv_delta_for_mean | 0 | NA | NA | 0 | NA | NA |

### native_all

| Metric / outcome | n | Pearson | Spearman | Paired matches | Within-match r | p |
|---|---:|---:|---:|---:|---:|---:|
| mechanical_APP / goals_against | 36 | 0.2962 | 0.3409 | 18 | 0.2745 | 0.3187 |
| mechanical_APP / shots_against | 24 | 0.1567 | 0.1600 | 12 | -0.0743 | 0.7470 |
| mechanical_APP / shots_per_100_player_possessions | 24 | 0.3714 | 0.3365 | 12 | 0.1250 | 0.6859 |
| mechanical_APP / possession_epv_for_end_mean | 22 | 0.3388 | 0.2919 | 11 | 0.1296 | 0.8625 |
| mechanical_APP / possession_epv_delta_for_mean | 22 | 0.3201 | 0.0130 | 11 | -0.5088 | 0.1905 |
| mechanical_SAE / goals_against | 36 | 0.2441 | 0.2395 | 18 | 0.2034 | 0.4580 |
| mechanical_SAE / shots_against | 24 | -0.1383 | -0.1565 | 12 | -0.2985 | 0.2713 |
| mechanical_SAE / shots_per_100_player_possessions | 24 | 0.0231 | -0.0313 | 12 | -0.1042 | 0.7646 |
| mechanical_SAE / possession_epv_for_end_mean | 22 | -0.0181 | -0.0649 | 11 | -0.0930 | 0.8067 |
| mechanical_SAE / possession_epv_delta_for_mean | 22 | 0.0437 | -0.0954 | 11 | -0.5606 | 0.1586 |
| danger_APP / goals_against | 36 | 0.0850 | 0.0195 | 18 | -0.0257 | 0.9147 |
| danger_APP / shots_against | 24 | -0.2377 | -0.3048 | 12 | -0.3169 | 0.1181 |
| danger_APP / shots_per_100_player_possessions | 24 | -0.0405 | -0.1435 | 12 | -0.1160 | 0.6256 |
| danger_APP / possession_epv_for_end_mean | 22 | -0.3469 | -0.3518 | 11 | -0.3760 | 0.0666 |
| danger_APP / possession_epv_delta_for_mean | 22 | 0.1375 | -0.0028 | 11 | -0.0671 | 0.8031 |
| danger_SAE / goals_against | 36 | 0.1443 | 0.1228 | 18 | -0.0561 | 0.7548 |
| danger_SAE / shots_against | 24 | -0.1405 | -0.1570 | 12 | -0.3254 | 0.2233 |
| danger_SAE / shots_per_100_player_possessions | 24 | 0.0726 | 0.0026 | 12 | -0.1164 | 0.6665 |
| danger_SAE / possession_epv_for_end_mean | 22 | -0.1382 | -0.1790 | 11 | -0.2484 | 0.2770 |
| danger_SAE / possession_epv_delta_for_mean | 22 | 0.2254 | 0.1621 | 11 | -0.0682 | 0.7634 |

### native_development

| Metric / outcome | n | Pearson | Spearman | Paired matches | Within-match r | p |
|---|---:|---:|---:|---:|---:|---:|
| mechanical_APP / goals_against | 26 | 0.1950 | 0.1962 | 13 | 0.0624 | 0.7504 |
| mechanical_APP / shots_against | 24 | 0.1567 | 0.1600 | 12 | -0.0743 | 0.7470 |
| mechanical_APP / shots_per_100_player_possessions | 24 | 0.3714 | 0.3365 | 12 | 0.1250 | 0.6859 |
| mechanical_APP / possession_epv_for_end_mean | 22 | 0.3388 | 0.2919 | 11 | 0.1296 | 0.8625 |
| mechanical_APP / possession_epv_delta_for_mean | 22 | 0.3201 | 0.0130 | 11 | -0.5088 | 0.1905 |
| mechanical_SAE / goals_against | 26 | 0.1678 | 0.1818 | 13 | -0.2276 | 0.3059 |
| mechanical_SAE / shots_against | 24 | -0.1383 | -0.1565 | 12 | -0.2985 | 0.2713 |
| mechanical_SAE / shots_per_100_player_possessions | 24 | 0.0231 | -0.0313 | 12 | -0.1042 | 0.7646 |
| mechanical_SAE / possession_epv_for_end_mean | 22 | -0.0181 | -0.0649 | 11 | -0.0930 | 0.8067 |
| mechanical_SAE / possession_epv_delta_for_mean | 22 | 0.0437 | -0.0954 | 11 | -0.5606 | 0.1586 |
| danger_APP / goals_against | 26 | -0.1705 | -0.1639 | 13 | -0.4611 | 0.0621 |
| danger_APP / shots_against | 24 | -0.2377 | -0.3048 | 12 | -0.3169 | 0.1181 |
| danger_APP / shots_per_100_player_possessions | 24 | -0.0405 | -0.1435 | 12 | -0.1160 | 0.6256 |
| danger_APP / possession_epv_for_end_mean | 22 | -0.3469 | -0.3518 | 11 | -0.3760 | 0.0666 |
| danger_APP / possession_epv_delta_for_mean | 22 | 0.1375 | -0.0028 | 11 | -0.0671 | 0.8031 |
| danger_SAE / goals_against | 26 | -0.0499 | -0.0468 | 13 | -0.4176 | 0.0992 |
| danger_SAE / shots_against | 24 | -0.1405 | -0.1570 | 12 | -0.3254 | 0.2233 |
| danger_SAE / shots_per_100_player_possessions | 24 | 0.0726 | 0.0026 | 12 | -0.1164 | 0.6665 |
| danger_SAE / possession_epv_for_end_mean | 22 | -0.1382 | -0.1790 | 11 | -0.2484 | 0.2770 |
| danger_SAE / possession_epv_delta_for_mean | 22 | 0.2254 | 0.1621 | 11 | -0.0682 | 0.7634 |

### native_evaluation

| Metric / outcome | n | Pearson | Spearman | Paired matches | Within-match r | p |
|---|---:|---:|---:|---:|---:|---:|
| mechanical_APP / goals_against | 8 | 0.1898 | 0.4597 | 4 | 0.1765 | 1.0000 |
| mechanical_APP / shots_against | 0 | NA | NA | 0 | NA | NA |
| mechanical_APP / shots_per_100_player_possessions | 0 | NA | NA | 0 | NA | NA |
| mechanical_APP / possession_epv_for_end_mean | 0 | NA | NA | 0 | NA | NA |
| mechanical_APP / possession_epv_delta_for_mean | 0 | NA | NA | 0 | NA | NA |
| mechanical_SAE / goals_against | 8 | 0.0749 | 0.0894 | 4 | 0.3515 | 0.7478 |
| mechanical_SAE / shots_against | 0 | NA | NA | 0 | NA | NA |
| mechanical_SAE / shots_per_100_player_possessions | 0 | NA | NA | 0 | NA | NA |
| mechanical_SAE / possession_epv_for_end_mean | 0 | NA | NA | 0 | NA | NA |
| mechanical_SAE / possession_epv_delta_for_mean | 0 | NA | NA | 0 | NA | NA |
| danger_APP / goals_against | 8 | 0.4444 | 0.3959 | 4 | 0.1582 | 1.0000 |
| danger_APP / shots_against | 0 | NA | NA | 0 | NA | NA |
| danger_APP / shots_per_100_player_possessions | 0 | NA | NA | 0 | NA | NA |
| danger_APP / possession_epv_for_end_mean | 0 | NA | NA | 0 | NA | NA |
| danger_APP / possession_epv_delta_for_mean | 0 | NA | NA | 0 | NA | NA |
| danger_SAE / goals_against | 8 | 0.2825 | 0.1788 | 4 | 0.0003 | 1.0000 |
| danger_SAE / shots_against | 0 | NA | NA | 0 | NA | NA |
| danger_SAE / shots_per_100_player_possessions | 0 | NA | NA | 0 | NA | NA |
| danger_SAE / possession_epv_for_end_mean | 0 | NA | NA | 0 | NA | NA |
| danger_SAE / possession_epv_delta_for_mean | 0 | NA | NA | 0 | NA | NA |

### native_repeat

| Metric / outcome | n | Pearson | Spearman | Paired matches | Within-match r | p |
|---|---:|---:|---:|---:|---:|---:|
| mechanical_APP / goals_against | 2 | NA | NA | 1 | NA | NA |
| mechanical_APP / shots_against | 0 | NA | NA | 0 | NA | NA |
| mechanical_APP / shots_per_100_player_possessions | 0 | NA | NA | 0 | NA | NA |
| mechanical_APP / possession_epv_for_end_mean | 0 | NA | NA | 0 | NA | NA |
| mechanical_APP / possession_epv_delta_for_mean | 0 | NA | NA | 0 | NA | NA |
| mechanical_SAE / goals_against | 2 | NA | NA | 1 | NA | NA |
| mechanical_SAE / shots_against | 0 | NA | NA | 0 | NA | NA |
| mechanical_SAE / shots_per_100_player_possessions | 0 | NA | NA | 0 | NA | NA |
| mechanical_SAE / possession_epv_for_end_mean | 0 | NA | NA | 0 | NA | NA |
| mechanical_SAE / possession_epv_delta_for_mean | 0 | NA | NA | 0 | NA | NA |
| danger_APP / goals_against | 2 | NA | NA | 1 | NA | NA |
| danger_APP / shots_against | 0 | NA | NA | 0 | NA | NA |
| danger_APP / shots_per_100_player_possessions | 0 | NA | NA | 0 | NA | NA |
| danger_APP / possession_epv_for_end_mean | 0 | NA | NA | 0 | NA | NA |
| danger_APP / possession_epv_delta_for_mean | 0 | NA | NA | 0 | NA | NA |
| danger_SAE / goals_against | 2 | NA | NA | 1 | NA | NA |
| danger_SAE / shots_against | 0 | NA | NA | 0 | NA | NA |
| danger_SAE / shots_per_100_player_possessions | 0 | NA | NA | 0 | NA | NA |
| danger_SAE / possession_epv_for_end_mean | 0 | NA | NA | 0 | NA | NA |
| danger_SAE / possession_epv_delta_for_mean | 0 | NA | NA | 0 | NA | NA |

No team-level paired test reached nominal 0.05. Development danger APP versus goals had r=-0.461, p=0.062; evaluation r=+0.158 (four matches). Shot and EPV outcomes are missing in evaluation and repeat populations.

## Goal-aligned descriptive study

Ten timestamped goal-associated anchors qualified (nine shots, one pass); six had coverage-matched same-team/period controls. Fifty-four other timestamped anchors lacked sufficient exposure. The intervals are -30 to -20, -20 to -10, and -10 to 0 seconds. Controls do not match pitch location, phase or score state.

| Framework / metric | All eligible means (three bins) | Controlled goal means | Control means | First-to-last change difference (95% match bootstrap) |
|---|---|---|---|---|
| mechanical APP | 40.194, 48.403, 45.347 | 35.982, 44.486, 43.016 | 47.800, 42.348, 41.546 | 13.289 [-0.825, 27.371] |
| mechanical EPP | 43.221, 45.336, 45.878 | 41.515, 43.899, 45.795 | 43.791, 43.894, 41.165 | NA |
| mechanical SAE | -3.027, 3.067, -0.532 | -5.533, 0.587, -2.779 | 4.009, -1.546, 0.381 | 6.382 [-3.865, 16.446] |
| danger APP | 41.306, 49.208, 40.800 | 37.815, 48.883, 40.468 | 49.993, 43.549, 40.459 | 12.187 [-0.774, 26.168] |
| danger EPP | 46.423, 45.118, 42.477 | 45.601, 45.955, 42.061 | 46.613, 45.998, 43.577 | NA |
| danger SAE | -5.117, 4.091, -1.677 | -7.786, 2.928, -1.592 | 3.380, -2.450, -3.118 | 12.691 [3.030, 21.987] |

Final-interval APP and SAE decline in the ten selected goal sequences, but first-to-last changes relative to controls do not support a sustained relative decline. Danger SAE change difference is positive; the six-cluster bootstrap is descriptive.

## Lagged player-possession study

Of 9,965 screened player-possession events in 11 usable development matches, 3,075 failed prior coverage and 6,141 failed prior continuity; 749 qualified. Complete cases: 734 EPV, 174 five-second outcomes, 108 ten-second outcomes. No evaluation or repeat observations qualified. The all population duplicates development exactly.

Predictors use matched certified suppression edges strictly before the landmark, with at least one second of exposure in the preceding two-second window. Context includes starting EPV, raw provider x/y and quadratic terms, phase and exposure. Association uses match-team-period fixed effects; held-match prediction omits those fixed effects. Shot and team-change outcomes use competing endpoints and censor unknown gaps/restarts. Shot timing is a possession-end proxy; team changes are not verified turnovers. EPV change is current player-possession end minus start within ten seconds, not fixed-horizon EPV.

| Outcome / model | Coefficient | n | Effect per 10 PP | 95% CI | p | Held-match MSE reduction | Improved folds |
|---|---|---:|---:|---|---:|---:|---:|
| epv_delta / mechanical_APP | mechanical_APP | 734 | 0.001594 | [-0.001715, 0.004903] | 0.3083 | -0.12% | 6/11 |
| epv_delta / danger_APP | danger_APP | 734 | 0.001048 | [-0.000556, 0.002653] | 0.1762 | +0.18% | 5/11 |
| epv_delta / mechanical_SAE | mechanical_SAE | 734 | 0.001372 | [-0.001436, 0.004180] | 0.3018 | -0.01% | 5/11 |
| epv_delta / danger_SAE | danger_SAE | 734 | 0.000991 | [-0.000467, 0.002448] | 0.1609 | +0.24% | 7/11 |
| epv_delta / joint_APP | mechanical_APP | 734 | 0.001469 | [-0.003287, 0.006224] | 0.5070 | -0.42% | 6/11 |
| epv_delta / joint_APP | danger_APP | 734 | 0.000137 | [-0.001940, 0.002214] | 0.8861 | -0.42% | 6/11 |
| epv_delta / joint_SAE | mechanical_SAE | 734 | 0.001081 | [-0.003155, 0.005318] | 0.5820 | -0.28% | 6/11 |
| epv_delta / joint_SAE | danger_SAE | 734 | 0.000319 | [-0.001892, 0.002529] | 0.7546 | -0.28% | 6/11 |
| shot_5s / mechanical_APP | mechanical_APP | 174 | 0.014243 | [-0.115246, 0.143731] | 0.8114 | +0.24% | 7/11 |
| shot_5s / danger_APP | danger_APP | 174 | -0.026897 | [-0.108593, 0.054800] | 0.4801 | -0.57% | 1/11 |
| shot_5s / mechanical_SAE | mechanical_SAE | 174 | 0.005909 | [-0.134318, 0.146136] | 0.9271 | -1.24% | 7/11 |
| shot_5s / danger_SAE | danger_SAE | 174 | -0.037745 | [-0.130766, 0.055275] | 0.3872 | -0.55% | 6/11 |
| shot_5s / joint_APP | mechanical_APP | 174 | 0.078076 | [-0.062395, 0.218547] | 0.2438 | +2.63% | 7/11 |
| shot_5s / joint_APP | danger_APP | 174 | -0.073618 | [-0.134895, -0.012341] | 0.0232 | +2.63% | 7/11 |
| shot_5s / joint_SAE | mechanical_SAE | 174 | 0.075767 | [-0.085554, 0.237088] | 0.3200 | +0.60% | 8/11 |
| shot_5s / joint_SAE | danger_SAE | 174 | -0.079576 | [-0.158162, -0.000990] | 0.0477 | +0.60% | 8/11 |
| shot_10s / mechanical_APP | mechanical_APP | 108 | 0.038839 | [-0.107093, 0.184772] | 0.5663 | +1.71% | 6/11 |
| shot_10s / danger_APP | danger_APP | 108 | -0.009013 | [-0.127577, 0.109550] | 0.8689 | -1.58% | 0/11 |
| shot_10s / mechanical_SAE | mechanical_SAE | 108 | 0.037833 | [-0.105365, 0.181031] | 0.5691 | -1.01% | 6/11 |
| shot_10s / danger_SAE | danger_SAE | 108 | -0.027242 | [-0.165446, 0.110961] | 0.6699 | -1.66% | 6/11 |
| shot_10s / joint_APP | mechanical_APP | 108 | 0.122553 | [-0.111583, 0.356689] | 0.2706 | +5.43% | 8/11 |
| shot_10s / joint_APP | danger_APP | 108 | -0.089696 | [-0.273213, 0.093821] | 0.3017 | +5.43% | 8/11 |
| shot_10s / joint_SAE | mechanical_SAE | 108 | 0.136939 | [-0.059902, 0.333780] | 0.1522 | +1.36% | 6/11 |
| shot_10s / joint_SAE | danger_SAE | 108 | -0.105990 | [-0.292943, 0.080962] | 0.2352 | +1.36% | 6/11 |
| team_change_5s / mechanical_APP | mechanical_APP | 174 | 0.009109 | [-0.123021, 0.141240] | 0.8810 | -1.46% | 0/11 |
| team_change_5s / danger_APP | danger_APP | 174 | -0.020681 | [-0.105525, 0.064164] | 0.5990 | -2.21% | 2/11 |
| team_change_5s / mechanical_SAE | mechanical_SAE | 174 | 0.024028 | [-0.119114, 0.167171] | 0.7162 | -1.45% | 4/11 |
| team_change_5s / danger_SAE | danger_SAE | 174 | -0.005565 | [-0.103029, 0.091899] | 0.9013 | -2.47% | 1/11 |
| team_change_5s / joint_APP | mechanical_APP | 174 | 0.056204 | [-0.147415, 0.259823] | 0.5523 | -3.57% | 2/11 |
| team_change_5s / joint_APP | danger_APP | 174 | -0.054314 | [-0.180211, 0.071584] | 0.3591 | -3.57% | 2/11 |
| team_change_5s / joint_SAE | mechanical_SAE | 174 | 0.056108 | [-0.176600, 0.288816] | 0.6029 | -4.44% | 0/11 |
| team_change_5s / joint_SAE | danger_SAE | 174 | -0.036542 | [-0.198905, 0.125821] | 0.6269 | -4.44% | 0/11 |
| team_change_10s / mechanical_APP | mechanical_APP | 108 | 0.032400 | [-0.160594, 0.225395] | 0.7162 | -2.55% | 2/11 |
| team_change_10s / danger_APP | danger_APP | 108 | 0.036852 | [-0.081319, 0.155023] | 0.5030 | -2.50% | 6/11 |
| team_change_10s / mechanical_SAE | mechanical_SAE | 108 | 0.004110 | [-0.168324, 0.176544] | 0.9587 | -2.83% | 5/11 |
| team_change_10s / danger_SAE | danger_SAE | 108 | 0.030174 | [-0.094244, 0.154593] | 0.6008 | -1.92% | 6/11 |
| team_change_10s / joint_APP | mechanical_APP | 108 | -0.005171 | [-0.291057, 0.280716] | 0.9686 | +0.53% | 7/11 |
| team_change_10s / joint_APP | danger_APP | 108 | 0.040256 | [-0.119067, 0.199579] | 0.5858 | +0.53% | 7/11 |
| team_change_10s / joint_SAE | mechanical_SAE | 108 | -0.052140 | [-0.294324, 0.190043] | 0.6418 | -0.16% | 7/11 |
| team_change_10s / joint_SAE | danger_SAE | 108 | 0.060158 | [-0.110867, 0.231183] | 0.4514 | -0.16% | 7/11 |

Joint APP shot prediction improved 2.63% at five seconds and 5.43% at ten seconds (7/11 and 8/11 folds). Joint five-second danger APP and SAE coefficients are nominally significant (p=0.0232 and 0.0477), but neither survives Bonferroni across 40 coefficients. Binary coefficients are probability units, not PP. No significant EPV or team-change association. No independent frozen-model outcome validation, no causal or generalizable prediction claim. Selection and competing-endpoint censoring may bias estimates; few match clusters limit inference. xT field coverage was audited, not used as realized xT; no genuine xG benchmark.

## Reproduction boundary

Run the two scripts below only with authorized local SkillCorner data and the authenticated private R66V6 restoration. They require NumPy and SciPy. Outputs contain private match-level evidence and must not be committed. The V2 script incorporates the owner-side floating-point centering correction; this is not a new empirical run.

```bash
python tools/validate_practical.py --release /path/to/private_release --raw /path/to/data --output /path/to/private_team_receipt.json
python tools/validate_possessions.py --release /path/to/private_release --raw /path/to/data --output /path/to/private_possession_receipt.json
```

Receipt SHA-256 (private evidence, not distributed):

- R69F32V: `6f16d02fa26dc072767fac906e29487b792b021b51cfb50a569c6b3ecc0f2b0b`
- R69F32V2: `d5dece96c36cefddb85108bc081aada10469f4f43eec2a8e4e19d8345e2a2a35`

Original receipt limitations:

- Whole-match outcomes vs qualified defensive subsets, not causal or full coverage.
- EPV is not xG or xT; player-possession events are not team possessions. No verified xG/xT fields assumed.
- EPV may share information with danger valuation, not independent proof.
- Within-match sign-flip p values exploratory, assume exchangeability, repeated teams and multiple tests limit inference.
- Goal control matches exposure only, not location, phase or score state; annotation may not identify all penalties/own goals. No post-goal inference.
- No refit or production modifications.
- Player-possession landmarks, not independent team possessions; prior window in immediately preceding same-team event; stringent selection.
- Shot time uses possession end proxy. Team change is observed next opposing possession, not verified turnover; unknown gaps/restarts censored, competing shot/team-change endpoint stops follow-up.
- EPV change over current event ending within 10s; not fixed-horizon EPV; EPV shares potential inputs with danger valuation.
- Complete-case starting EPV/location/phase required for all adjusted analyses; missing values not imputed.
- Raw x/y provider coordinates with match-team-period fixed effects for association; cross-match prediction uses raw coordinate convention and no team/period effects.
- Cluster robust t intervals approximate with few matches; multiple exploratory comparisons not confirmatory. Leave-one-match-out validation of outcome regressions, not independent evaluation of frozen suppression models.
- xthreat field coverage only; no verified realized xT aggregation; xG and directional progression not inferred.
- No frozen model refit or application changes.
