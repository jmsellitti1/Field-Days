from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_WORKBOOK = PROJECT_ROOT / "Field_Days.xlsx"
REQUIRED_COLUMNS = ("Date", "Team 1", "Team 2", "Score", "MVP", "Clown of the Match")
VALUE_REQUIRED_COLUMNS = ("Date", "Team 1", "Team 2", "Score")
SCORE_RE = re.compile(r"^\s*(\d+)\s*-\s*(\d+)\s*$")
GAME_RE = re.compile(r"^\s*(.+?)\s*\((\d+)\s*-\s*(\d+)\)\s*$")


class DataValidationError(ValueError):
    """Raised when the Days sheet cannot be interpreted safely."""


def _date_value(value) -> date:
    parsed = pd.to_datetime(value, errors="raise")
    return parsed.date()


def _score(value, *, day_id: str, field: str) -> tuple[int, int]:
    match = SCORE_RE.fullmatch(str(value))
    if not match:
        raise DataValidationError(f"{day_id}: {field} must use the format number-number; got {value!r}.")
    return int(match.group(1)), int(match.group(2))


def _roster(value, *, day_id: str, field: str) -> list[str]:
    names = [part.strip() for part in str(value).split(",") if part.strip()]
    if not names:
        raise DataValidationError(f"{day_id}: {field} must contain at least one player.")
    if len(names) != len(set(names)):
        raise DataValidationError(f"{day_id}: {field} contains a repeated player name.")
    return names


def load_days(workbook: Path | str = DEFAULT_WORKBOOK) -> tuple[list[dict], list[dict]]:
    """Read and normalize only the Days sheet. The workbook is never modified."""
    workbook = Path(workbook)
    if not workbook.is_file():
        raise FileNotFoundError(f"Field Days workbook not found: {workbook}")
    try:
        frame = pd.read_excel(workbook, sheet_name="Days")
    except ValueError as exc:
        raise DataValidationError("The workbook must contain a worksheet named 'Days'.") from exc

    missing = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing:
        raise DataValidationError("Days worksheet is missing required columns: " + ", ".join(missing))

    game_columns = sorted(
        (column for column in frame.columns if re.fullmatch(r"Game\s+\d+", str(column).strip())),
        key=lambda column: int(re.search(r"\d+", str(column)).group()),
    )
    days: list[dict] = []
    warnings: list[dict] = []

    for excel_row, (_, row) in enumerate(frame.iterrows(), start=2):
        if all(pd.isna(value) for value in row):
            continue
        day_id = f"day-{excel_row - 1:04d}"
        try:
            empty_required = [column for column in VALUE_REQUIRED_COLUMNS if pd.isna(row[column]) or not str(row[column]).strip()]
            if empty_required:
                raise DataValidationError("missing required values in " + ", ".join(empty_required))
            day_date = _date_value(row["Date"])
            team1 = _roster(row["Team 1"], day_id=day_id, field="Team 1")
            team2 = _roster(row["Team 2"], day_id=day_id, field="Team 2")
            day_score = _score(row["Score"], day_id=day_id, field="Score")
        except (TypeError, ValueError, pd.errors.ParserError) as exc:
            raise DataValidationError(f"Excel row {excel_row}: {exc}") from exc

        day_warnings: list[str] = []
        overlap = sorted(set(team1).intersection(team2))
        if overlap:
            raise DataValidationError(f"{day_id}: players appear on both teams: {', '.join(overlap)}.")
        if day_score[0] == day_score[1]:
            day_warnings.append("Day score is tied; ties are unexpected and need review.")

        games = []
        calculated_day_score = [0, 0]
        for column in game_columns:
            value = row[column]
            if pd.isna(value) or not str(value).strip():
                continue
            match = GAME_RE.fullmatch(str(value))
            if not match:
                raise DataValidationError(f"{day_id}: {column} has an invalid result: {value!r}.")
            game_type = match.group(1).strip()
            score1, score2 = int(match.group(2)), int(match.group(3))
            if not game_type:
                raise DataValidationError(f"{day_id}: {column} is missing a game type.")
            if score1 == score2:
                day_warnings.append(f"{column} ({game_type}) is tied; matchup winner is unclear.")
                winner = 0
            elif score1 > score2:
                winner = 1
                calculated_day_score[0] += 1
            else:
                winner = 2
                calculated_day_score[1] += 1
            games.append({
                "type": game_type,
                "column": str(column),
                "team1_score": score1,
                "team2_score": score2,
                "winner": winner,
                "raw": str(value).strip(),
            })

        if not games:
            day_warnings.append("No individual game results are entered.")
        if tuple(calculated_day_score) != day_score:
            day_warnings.append(
                f"Score column is {day_score[0]}-{day_score[1]}, while the game results total "
                f"{calculated_day_score[0]}-{calculated_day_score[1]}."
            )

        roster = set(team1 + team2)
        awards = {}
        for key, column in (("mvp", "MVP"), ("clown", "Clown of the Match")):
            value = row[column]
            name = None if pd.isna(value) else str(value).strip() or None
            if name and name not in roster:
                day_warnings.append(f"{column} recipient {name!r} is not on either roster.")
            awards[key] = name

        day = {
            "id": day_id,
            "excel_row": excel_row,
            "date": day_date.isoformat(),
            "display_date": day_date.strftime("%b %d, %Y").replace(" 0", " "),
            "year": day_date.year,
            "teams": {"team1": team1, "team2": team2},
            "score": {"team1": day_score[0], "team2": day_score[1]},
            "games": games,
            "awards": awards,
            "warnings": day_warnings,
        }
        days.append(day)
        if day_warnings:
            warnings.append({"day_id": day_id, "date": day["date"], "messages": day_warnings})

    return days, warnings
