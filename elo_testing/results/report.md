# ELO experiment results

Analyzed 27 Field Days and 15 players. Predictive metrics use the final 10 day(s), starting at chronological day 18; every prediction uses only earlier days.

## Appearance analysis

| Group | Players | Mean ELO | Median ELO | Day win rate | Individual game win rate | MVP/appearance | Clown/appearance |
|---|---:|---:|---:|---:|---:|---:|---:|
| Developing | 7 | 1499.000 | 1523.000 | 70.6% | 55.1% | 0.0% | 2.4% |
| Established | 8 | 1489.625 | 1460.500 | 48.3% | 49.4% | 14.0% | 13.5% |

ELO correlations: `{"appearances": 0.0206, "clown_per_appearance": -0.4861, "day_win_pct": 0.4665, "individual_game_win_pct": 0.4675, "mvp_per_appearance": 0.576}`.

## Team and teammate analysis

Generated 120 player-teammate record rows. Shared-pair comparisons are flagged reliable only at 3+ common appearances. Team rating residuals compare actual team-1 outcome with the pre-day production ELO expectation; no current-day outcomes enter ratings or features.
Regularized logistic models require at least 8 resolved prior days before fitting.

## Walk-forward model comparison

Regularization was selected on the first 17 chronological days; the later holdout was not used for tuning. Accuracy excludes tied days; Brier/log loss include ties as 0.5; ROC AUC excludes tied days and is unavailable when only one outcome class is present.

| Model | N | Accuracy | Brier | Log loss | ROC AUC |
|---|---:|---:|---:|---:|---:|
| coin_flip_baseline | 10 | 0.400 | 0.250 | 0.693 | 0.500 |
| appearance_shrunk_elo | 10 | 0.400 | 0.277 | 0.747 | 0.167 |
| elo_scale_500 | 10 | 0.300 | 0.278 | 0.750 | 0.167 |
| elo_400 | 10 | 0.300 | 0.286 | 0.765 | 0.167 |
| elo_scale_300 | 10 | 0.300 | 0.298 | 0.792 | 0.167 |
| elo_scale_200 | 10 | 0.300 | 0.325 | 0.849 | 0.167 |
| pre_day_logistic | 10 | 0.500 | 0.347 | 1.276 | 0.417 |
| composition_adjusted | 10 | 0.400 | 0.397 | 1.223 | 0.333 |
| historical_success_baseline | 10 | 0.100 | 0.512 | 1.276 | 0.083 |

appearance_shrunk_elo modestly improves Brier score and log loss without reducing accuracy versus ELO on this holdout; however, it does not beat the 50/50 benchmark on Brier score.

The sample is small and temporally uneven; these exploratory results are not evidence to replace the production formula.

## Outputs

See the adjacent CSV/JSON files and `appearance_groups.png`, `team_performance.png`, `calibration.png`, and `predicted_vs_actual.png`.
