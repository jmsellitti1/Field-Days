from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(PROJECT_ROOT))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from analysis.calculations import dashboard_data
from analysis.data_loader import DEFAULT_WORKBOOK, load_days
from elo_testing.appearance import analyze_appearances
from elo_testing.composition import (
    MIN_LOGISTIC_TRAINING_DAYS,
    MIN_SHARED_APPEARANCES,
    analyze_teammates,
    build_day_features,
)
from elo_testing.predictive import walk_forward


ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"


def _write_csv(path: Path, rows: list[dict]) -> None:
    columns = list(rows[0]) if rows else []
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        if columns:
            writer.writeheader()
            writer.writerows(rows)


def _plot_appearances(analysis: dict) -> None:
    groups = ("developing", "established")
    labels = ("Developing (<10)", "Established (10+)")
    fields = ("elo", "day_win_pct", "individual_game_win_pct")
    titles = ("ELO", "Day win rate", "Individual game win rate")
    figure, axes = plt.subplots(1, 3, figsize=(12, 4))
    for axis, field, title in zip(axes, fields, titles):
        values = [
            [row[field] for row in analysis["players"] if row["group"] == group and row[field] is not None]
            for group in groups
        ]
        axis.boxplot(values, patch_artist=True)
        axis.set_xticks([1, 2], labels)
        axis.set_title(title)
        axis.tick_params(axis="x", rotation=15)
    figure.suptitle("Appearance groups (all players retained)")
    figure.tight_layout()
    figure.savefig(RESULTS / "appearance_groups.png", dpi=150)
    plt.close(figure)


def _plot_composition(features: list[dict]) -> None:
    figure, axis = plt.subplots(figsize=(8, 4))
    x = [row["predicted_team1_win_probability"] for row in features]
    y = [row["outcome"] for row in features]
    axis.scatter(x, y, alpha=0.75)
    axis.plot([0, 1], [0, 1], linestyle="--", color="gray")
    axis.set(xlabel="Predicted Team 1 win probability from pre-day ELO",
             ylabel="Actual Team 1 outcome (1 / 0.5 / 0)")
    axis.set_title("Team performance versus combined pre-day ELO")
    figure.tight_layout()
    figure.savefig(RESULTS / "team_performance.png", dpi=150)
    plt.close(figure)


def _plot_predictions(result: dict) -> None:
    models = list(result["calibration"])
    figure, axis = plt.subplots(figsize=(7, 6))
    axis.plot([0, 1], [0, 1], linestyle="--", color="gray", label="Ideal calibration")
    for name in models:
        bins = [row for row in result["calibration"][name] if row["count"]]
        axis.plot(
            [row["mean_predicted_probability"] for row in bins],
            [row["observed_team1_win_rate"] for row in bins],
            marker="o",
            label=name,
        )
    axis.set(xlim=(0, 1), ylim=(0, 1), xlabel="Mean predicted probability", ylabel="Observed Team 1 win rate")
    axis.set_title("Walk-forward calibration (held-out final days)")
    axis.legend(fontsize=7)
    figure.tight_layout()
    figure.savefig(RESULTS / "calibration.png", dpi=150)
    plt.close(figure)

    figure, axis = plt.subplots(figsize=(7, 6))
    for name in ("elo_400", "composition_adjusted", "pre_day_logistic", "coin_flip_baseline"):
        rows = [row for row in result["predictions"] if row["holdout"]]
        axis.scatter([row["actual_team1_outcome"] for row in rows],
                     [row["predictions"][name] for row in rows], label=name, alpha=0.7)
    axis.plot([0, 1], [0, 1], linestyle="--", color="gray")
    axis.set(xlim=(0, 1), ylim=(0, 1), xlabel="Actual outcome", ylabel="Predicted Team 1 probability")
    axis.set_title("Held-out predicted versus actual outcomes")
    axis.legend(fontsize=7)
    figure.tight_layout()
    figure.savefig(RESULTS / "predicted_vs_actual.png", dpi=150)
    plt.close(figure)


def run_experiments(workbook: Path | str = DEFAULT_WORKBOOK) -> dict:
    RESULTS.mkdir(parents=True, exist_ok=True)
    days, warnings = load_days(workbook)
    dashboard = dashboard_data(days, warnings, source_name=Path(workbook).name)
    history = dashboard["elo_history"]
    appearances = analyze_appearances(days, dashboard["rankings"]["all"])
    teammate_rows = analyze_teammates(days, history)
    team_features = build_day_features(history)
    predictions = walk_forward(history)

    (RESULTS / "appearance_analysis.json").write_text(json.dumps(appearances, indent=2) + "\n", encoding="utf-8")
    (RESULTS / "prediction_results.json").write_text(json.dumps(predictions, indent=2) + "\n", encoding="utf-8")
    _write_csv(RESULTS / "appearance_players.csv", appearances["players"])
    _write_csv(RESULTS / "teammate_records.csv", teammate_rows)
    _write_csv(RESULTS / "team_elo_residuals.csv", [
        {
            "day_id": row["day_id"],
            "date": history["days"][index]["date"],
            "team1_average_pre_rating": row["team_metrics"]["team1"]["avg_rating"],
            "team2_average_pre_rating": row["team_metrics"]["team2"]["avg_rating"],
            "team1_combined_pre_rating": row["team_metrics"]["team1"]["avg_rating"] * row["team_metrics"]["team1"]["size"],
            "team2_combined_pre_rating": row["team_metrics"]["team2"]["avg_rating"] * row["team_metrics"]["team2"]["size"],
            "predicted_team1_win_probability": history["days"][index]["predicted_team1_win_probability"],
            "actual_team1_outcome": row["outcome"],
            "team1_performance_minus_expectation": row["outcome"] - history["days"][index]["predicted_team1_win_probability"],
        }
        for index, row in enumerate(team_features)
    ])
    _write_csv(RESULTS / "model_comparison.csv", predictions["metrics"])
    prediction_rows = [
        {"day_id": row["day_id"], "date": row["date"], "holdout": row["holdout"],
         "actual_team1_outcome": row["actual_team1_outcome"], **row["predictions"]}
        for row in predictions["predictions"]
    ]
    _write_csv(RESULTS / "predictions.csv", prediction_rows)
    _plot_appearances(appearances)
    _plot_composition(team_features)
    _plot_predictions(predictions)
    _write_report(appearances, teammate_rows, predictions, len(days), len(dashboard["metadata"]["players"]))
    return {"appearance": appearances, "teammates": teammate_rows, "predictions": predictions}


def _write_report(appearances: dict, teammates: list[dict], prediction: dict, day_count: int, player_count: int) -> None:
    metrics = prediction["metrics"]
    baseline = next((row for row in metrics if row["model"] == "elo_400"), None)
    candidates = [
        row for row in metrics
        if row["model"] not in ("elo_400", "coin_flip_baseline", "historical_success_baseline")
    ]
    wins = [
        row for row in candidates
        if baseline
        and row["accuracy"] is not None
        and baseline["accuracy"] is not None
        and row["brier_score"] < baseline["brier_score"]
        and row["log_loss"] < baseline["log_loss"]
        and row["accuracy"] >= baseline["accuracy"]
    ]
    best = min(candidates, key=lambda row: row["brier_score"]) if candidates else None
    coin_flip = next((row for row in metrics if row["model"] == "coin_flip_baseline"), None)
    if wins:
        verdict = (
            f"{wins[0]['model']} modestly improves Brier score and log loss without reducing accuracy versus ELO "
            "on this holdout"
            + (
                "; however, it does not beat the 50/50 benchmark on Brier score."
                if coin_flip and wins[0]["brier_score"] > coin_flip["brier_score"] else "."
            )
        )
    else:
        verdict = "No experimental model convincingly outperforms existing ELO on the holdout."
    appearance_groups = appearances["groups"]
    lines = [
        "# ELO experiment results",
        "",
        f"Analyzed {day_count} Field Days and {player_count} players. Predictive metrics use the final "
        f"{prediction['holdout_day_count']} day(s), starting at chronological day "
        f"{prediction['holdout_start_day_number']}; every prediction uses only earlier days.",
        "",
        "## Appearance analysis",
        "",
        "| Group | Players | Mean ELO | Median ELO | Day win rate | Individual game win rate | MVP/appearance | Clown/appearance |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for group in ("developing", "established"):
        stat = appearance_groups[group]
        lines.append(
            f"| {group.title()} | {stat['player_count']} | {_fmt(stat['mean_elo'])} | {_fmt(stat['median_elo'])} | "
            f"{_pct(stat['mean_day_win_pct'])} | {_pct(stat['mean_individual_game_win_pct'])} | "
            f"{_pct(stat['mean_mvp_per_appearance'])} | {_pct(stat['mean_clown_per_appearance'])} |"
        )
    lines += ["", f"ELO correlations: `{json.dumps(appearances['elo_correlations'], sort_keys=True)}`."]
    if appearances["insufficient_sample_flags"]:
        lines += ["", "Insufficient-sample flags: " + "; ".join(appearances["insufficient_sample_flags"]) + "."]
    lines += [
        "",
        "## Team and teammate analysis",
        "",
        f"Generated {len(teammates)} player-teammate record rows. Shared-pair comparisons are flagged reliable only at "
        f"{MIN_SHARED_APPEARANCES}+ common appearances. Team rating residuals compare actual team-1 outcome with "
        "the pre-day production ELO expectation; no current-day outcomes enter ratings or features.",
        f"Regularized logistic models require at least {MIN_LOGISTIC_TRAINING_DAYS} resolved prior days before fitting.",
        "",
        "## Walk-forward model comparison",
        "",
        f"Regularization was selected on the first {prediction['holdout_start_day_number'] - 1} chronological days; "
        "the later holdout was not used for tuning. Accuracy excludes tied days; Brier/log loss include ties as 0.5; "
        "ROC AUC excludes tied days and is unavailable when only one outcome class is present.",
        "",
        "| Model | N | Accuracy | Brier | Log loss | ROC AUC |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in metrics:
        lines.append(
            f"| {row['model']} | {row['n']} | {_fmt(row['accuracy'])} | {_fmt(row['brier_score'])} | "
            f"{_fmt(row['log_loss'])} | {_fmt(row['roc_auc'])} |"
        )
    lines += [
        "",
        verdict,
        "",
        "The sample is small and temporally uneven; these exploratory results are not evidence to replace the production formula.",
        "",
        "## Outputs",
        "",
        "See the adjacent CSV/JSON files and `appearance_groups.png`, `team_performance.png`, "
        "`calibration.png`, and `predicted_vs_actual.png`.",
        "",
    ]
    (RESULTS / "report.md").write_text("\n".join(lines), encoding="utf-8")


def _fmt(value) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def _pct(value) -> str:
    return "n/a" if value is None else f"{value:.1%}"


if __name__ == "__main__":
    result = run_experiments()
    print(
        f"Generated offline ELO experiments for {len(result['predictions']['predictions'])} days "
        f"in {RESULTS}."
    )
