from __future__ import annotations

from collections import Counter, defaultdict
from itertools import combinations

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


MIN_SHARED_APPEARANCES = 3
MIN_LOGISTIC_TRAINING_DAYS = 8


def _outcome_for(name: str, day: dict) -> float:
    outcome = day["actual_team1_outcome_value"]
    return outcome if name in day["teams"]["team1"] else 1 - outcome


def analyze_teammates(days: list[dict], elo_history: dict) -> list[dict]:
    """Compare each player's outcomes with a teammate and on days without them."""
    totals = defaultdict(lambda: Counter())
    together = defaultdict(lambda: Counter())
    for day, snapshot in zip(
        sorted(days, key=lambda row: (row["date"], row["excel_row"])),
        elo_history["days"],
    ):
        rosters = (day["teams"]["team1"], day["teams"]["team2"])
        for roster in rosters:
            for name in roster:
                totals[name]["appearances"] += 1
                outcome = _outcome_for(name, snapshot)
                totals[name]["wins"] += int(outcome == 1)
                totals[name]["ties"] += int(outcome == 0.5)
                for teammate in roster:
                    if teammate != name:
                        pair = tuple(sorted((name, teammate), key=str.casefold))
                        together[pair]["appearances"] += 1
                        together[pair]["wins"] += int(outcome == 1)
                        together[pair]["ties"] += int(outcome == 0.5)

    output = []
    for (first, second), shared in sorted(together.items(), key=lambda item: (item[0][0].casefold(), item[0][1].casefold())):
        per_player = []
        for name, teammate in ((first, second), (second, first)):
            shared_stat = together[(first, second)]
            own_wins = shared_stat["wins"]
            own_ties = shared_stat["ties"]
            nonshared = totals[name]["appearances"] - shared_stat["appearances"]
            without_wins = totals[name]["wins"] - own_wins
            without_ties = totals[name]["ties"] - own_ties
            with_pct = (own_wins + 0.5 * own_ties) / shared_stat["appearances"]
            without_pct = (without_wins + 0.5 * without_ties) / nonshared if nonshared else None
            per_player.append({
                "player": name,
                "teammate": teammate,
                "shared_appearances": shared_stat["appearances"],
                "record_with": _record(own_wins, shared_stat["appearances"] - own_wins - own_ties, own_ties),
                "win_pct_with": round(with_pct, 4),
                "appearances_without": nonshared,
                "record_without": (
                    _record(without_wins, nonshared - without_wins - without_ties, without_ties)
                    if nonshared else None
                ),
                "win_pct_without": round(without_pct, 4) if without_pct is not None else None,
                "difference_with_minus_without": (
                    round(with_pct - without_pct, 4) if without_pct is not None else None
                ),
                "meets_minimum_sample": shared_stat["appearances"] >= MIN_SHARED_APPEARANCES,
            })
        output.extend(per_player)
    return output


def build_day_features(elo_history: dict) -> list[dict]:
    """Build pre-day team features; update shared-player counts only after each day."""
    shared_pairs = Counter()
    player_records = defaultdict(lambda: [0, 0, 0])
    output = []
    for snapshot in elo_history["days"]:
        player_rows = {row["name"]: row for row in snapshot["players"]}
        team_rows = {side: [player_rows[name] for name in snapshot["teams"][side]] for side in ("team1", "team2")}
        metrics = {}
        for side, roster in snapshot["teams"].items():
            rows = team_rows[side]
            ratings = [row["pre_rating"] for row in rows]
            count = len(roster)
            pair_counts = [
                shared_pairs[tuple(sorted(pair, key=str.casefold))]
                for pair in combinations(roster, 2)
            ]
            records = [player_records[name] for name in roster]
            metrics[side] = {
                "avg_rating": float(np.mean(ratings)),
                "rating_spread": float(np.std(ratings)),
                "avg_appearances": float(np.mean([row["appearances_before"] for row in rows])),
                "total_appearances": sum(row["appearances_before"] for row in rows),
                "avg_familiarity": float(np.mean(pair_counts)) if pair_counts else 0.0,
                "prior_win_rate": (
                    sum(record[0] + record[2] * 0.5 for record in records)
                    + 2.5 * count
                ) / (sum(record[1] for record in records) + 5 * count),
                "size": count,
            }
        first, second = metrics["team1"], metrics["team2"]
        output.append({
            "day_id": snapshot["day_id"],
            "predicted_team1_win_probability": snapshot["predicted_team1_win_probability"],
            "features": {
                "rating_difference": first["avg_rating"] - second["avg_rating"],
                "spread_difference": first["rating_spread"] - second["rating_spread"],
                "average_appearances_difference": first["avg_appearances"] - second["avg_appearances"],
                "total_appearances_difference": first["total_appearances"] - second["total_appearances"],
                "familiarity_difference": first["avg_familiarity"] - second["avg_familiarity"],
                "roster_size_difference": first["size"] - second["size"],
            },
            "team_metrics": metrics,
            "outcome": snapshot["actual_team1_outcome_value"],
        })
        for roster in snapshot["teams"].values():
            for pair in combinations(roster, 2):
                shared_pairs[tuple(sorted(pair, key=str.casefold))] += 1
        for side, roster in snapshot["teams"].items():
            outcome = snapshot["actual_team1_outcome_value"]
            team_outcome = outcome if side == "team1" else 1 - outcome
            for name in roster:
                player_records[name][0] += int(team_outcome == 1)
                player_records[name][1] += 1
                player_records[name][2] += int(team_outcome == 0.5)
    return output


def fit_logistic(features: list[list[float]], outcomes: list[float], regularization: float = 1.0):
    """Fit a modest regularized binary model; ties are treated as half-outcomes by callers."""
    labels = [int(value) for value in outcomes]
    if len(labels) < MIN_LOGISTIC_TRAINING_DAYS or len(set(labels)) < 2:
        return None
    model = make_pipeline(
        StandardScaler(),
        LogisticRegression(C=regularization, max_iter=1000, random_state=0),
    )
    model.fit(np.asarray(features, dtype=float), np.asarray(labels, dtype=int))
    return model


def _record(wins: int, losses: int, ties: int) -> str:
    return f"{wins}-{losses}" + (f"-{ties}" if ties else "")
