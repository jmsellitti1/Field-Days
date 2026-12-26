from __future__ import annotations

import math

from sklearn.metrics import roc_auc_score


def calculate_metrics(actual: list[float], predicted: list[float]) -> dict:
    if not actual:
        return {"n": 0, "accuracy": None, "brier_score": None, "log_loss": None, "roc_auc": None}
    clipped = [min(max(value, 1e-15), 1 - 1e-15) for value in predicted]
    resolved = [(truth, probability) for truth, probability in zip(actual, clipped) if truth in (0, 1)]
    accuracy = (
        sum((probability >= 0.5) == bool(truth) for truth, probability in resolved) / len(resolved)
        if resolved else None
    )
    auc = None
    if len({truth for truth, _ in resolved}) == 2:
        auc = float(roc_auc_score([truth for truth, _ in resolved], [probability for _, probability in resolved]))
    return {
        "n": len(actual),
        "resolved_n": len(resolved),
        "accuracy": accuracy,
        "brier_score": sum((probability - truth) ** 2 for truth, probability in zip(actual, clipped)) / len(actual),
        "log_loss": -sum(
            truth * math.log(probability) + (1 - truth) * math.log(1 - probability)
            for truth, probability in zip(actual, clipped)
        ) / len(actual),
        "roc_auc": auc,
    }


def calibration_bins(actual: list[float], predicted: list[float], bins: int = 5) -> list[dict]:
    rows = []
    for index in range(bins):
        lower, upper = index / bins, (index + 1) / bins
        members = [
            (truth, probability) for truth, probability in zip(actual, predicted)
            if lower <= probability < upper or index == bins - 1 and probability == 1
        ]
        rows.append({
            "bin": f"{lower:.1f}-{upper:.1f}",
            "count": len(members),
            "mean_predicted_probability": sum(p for _, p in members) / len(members) if members else None,
            "observed_team1_win_rate": sum(y for y, _ in members) / len(members) if members else None,
        })
    return rows
