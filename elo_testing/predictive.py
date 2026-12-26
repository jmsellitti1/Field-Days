from __future__ import annotations

import math

from .composition import MIN_LOGISTIC_TRAINING_DAYS, build_day_features, fit_logistic
from .metrics import calculate_metrics, calibration_bins


SCALES = (200, 300, 400, 500)
REGULARIZATION_CANDIDATES = (0.1, 1.0, 10.0)
LOGISTIC_FEATURES = (
    "rating_difference",
    "average_appearances_difference",
    "total_appearances_difference",
    "roster_size_difference",
)
COMPOSITION_FEATURES = (
    "rating_difference",
    "spread_difference",
    "familiarity_difference",
    "roster_size_difference",
)


def _probability(difference: float, scale: float = 400) -> float:
    return 1 / (1 + 10 ** (-difference / scale))


def _team_uncertainty_adjusted(snapshot: dict) -> float:
    players = {row["name"]: row for row in snapshot["players"]}
    team_ratings = {}
    for side, roster in snapshot["teams"].items():
        shrunk = [
            1500 + (players[name]["pre_rating"] - 1500)
            * players[name]["appearances_before"] / (players[name]["appearances_before"] + 5)
            for name in roster
        ]
        team_ratings[side] = sum(shrunk) / len(shrunk)
    return _probability(team_ratings["team1"] - team_ratings["team2"])


def _tune_regularization(features: list[list[float]], outcomes: list[float], split: int) -> float:
    scores = []
    for candidate in REGULARIZATION_CANDIDATES:
        predictions = []
        truths = []
        for index in range(MIN_LOGISTIC_TRAINING_DAYS, split):
            prior_y = [int(value) for value in outcomes[:index] if value in (0, 1)]
            prior_x = [features[row] for row in range(index) if outcomes[row] in (0, 1)]
            if len(set(prior_y)) < 2:
                continue
            model = fit_logistic(prior_x, prior_y, regularization=candidate)
            if model is not None:
                predictions.append(float(model.predict_proba([features[index]])[0][1]))
                truths.append(outcomes[index])
        metric = calculate_metrics(truths, predictions)
        scores.append((metric["log_loss"] if metric["log_loss"] is not None else float("inf"), candidate))
    return min(scores)[1] if scores else 1.0


def walk_forward(elo_history: dict) -> dict:
    """Predict each day from strictly prior snapshots, holding out the final 40%."""
    snapshots = elo_history["days"]
    features = build_day_features(elo_history)
    count = len(snapshots)
    holdout_start = min(max(1, math.ceil(count * 0.6)), count)
    outcomes = [snapshot["actual_team1_outcome_value"] for snapshot in snapshots]
    comp_x = [[row["features"][key] for key in COMPOSITION_FEATURES] for row in features]
    logistic_x = [[row["features"][key] for key in LOGISTIC_FEATURES] for row in features]
    comp_c = _tune_regularization(comp_x, outcomes, holdout_start)
    logistic_c = _tune_regularization(logistic_x, outcomes, holdout_start)

    prior_player_results = {}
    predictions = []
    for index, snapshot in enumerate(snapshots):
        outcome = outcomes[index]
        row_features = features[index]
        p = {
            "elo_400": snapshot["predicted_team1_win_probability"],
            **{
                f"elo_scale_{scale}": _probability(snapshot["rating_difference"], scale)
                for scale in SCALES if scale != 400
            },
            "appearance_shrunk_elo": _team_uncertainty_adjusted(snapshot),
        }
        prior_outcomes = [outcomes[previous] for previous in range(index) if outcomes[previous] in (0, 1)]
        for label, matrix, vector, c_value in (
            ("composition_adjusted", comp_x, row_features["features"], comp_c if index >= holdout_start else 1.0),
            ("pre_day_logistic", logistic_x, row_features["features"], logistic_c if index >= holdout_start else 1.0),
        ):
            training_x = [matrix[previous] for previous in range(index) if outcomes[previous] in (0, 1)]
            model = fit_logistic(training_x, prior_outcomes, regularization=c_value)
            p[label] = float(model.predict_proba([matrix[index]])[0][1]) if model is not None else 0.5

        teams = snapshot["teams"]
        prior_success1 = sum(
            prior_player_results.get(name, [0, 0])[0] / max(prior_player_results.get(name, [0, 0])[1], 1)
            for name in teams["team1"]
        ) / len(teams["team1"])
        prior_success2 = sum(
            prior_player_results.get(name, [0, 0])[0] / max(prior_player_results.get(name, [0, 0])[1], 1)
            for name in teams["team2"]
        ) / len(teams["team2"])
        p["historical_success_baseline"] = 0.75 if prior_success1 > prior_success2 else 0.25 if prior_success1 < prior_success2 else 0.5
        p["coin_flip_baseline"] = 0.5
        predictions.append({
            "day_id": snapshot["day_id"],
            "date": snapshot["date"],
            "day_number": snapshot["day_number"],
            "actual_team1_outcome": outcome,
            "holdout": index >= holdout_start,
            "predictions": p,
            "rating_difference": snapshot["rating_difference"],
        })
        # Update history only after this day's prediction and result are recorded.
        for side, roster in teams.items():
            team_outcome = outcome if side == "team1" else 1 - outcome
            for name in roster:
                totals = prior_player_results.setdefault(name, [0, 0])
                totals[0] += float(team_outcome)
                totals[1] += 1

    model_names = list(predictions[0]["predictions"]) if predictions else []
    holdout = [row for row in predictions if row["holdout"]]
    actual = [row["actual_team1_outcome"] for row in holdout]
    comparison = []
    for name in model_names:
        probs = [row["predictions"][name] for row in holdout]
        comparison.append({"model": name, **calculate_metrics(actual, probs)})
    comparison.sort(key=lambda row: (
        row["brier_score"] if row["brier_score"] is not None else float("inf"),
        row["log_loss"] if row["log_loss"] is not None else float("inf"),
    ))
    calibrations = {
        name: calibration_bins(actual, [row["predictions"][name] for row in holdout])
        for name in model_names
    }
    return {
        "holdout_start_day_number": holdout_start + 1,
        "holdout_day_count": len(holdout),
        "tuned_regularization": {
            "composition_adjusted": comp_c,
            "pre_day_logistic": logistic_c,
        },
        "metrics": comparison,
        "calibration": calibrations,
        "predictions": predictions,
    }
