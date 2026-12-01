from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from itertools import combinations


DEFAULT_K = 24
INITIAL_ELO = 1500


def _record(wins: int, losses: int, ties: int = 0) -> str:
    return f"{wins}-{losses}" + (f"-{ties}" if ties else "")


def _pct(wins: int, losses: int, ties: int = 0) -> float | None:
    total = wins + losses + ties
    return round((wins + ties / 2) / total, 4) if total else None


def _players_in(days: list[dict]) -> list[str]:
    return sorted(
        {name for day in days for roster in day["teams"].values() for name in roster},
        key=str.casefold,
    )


def player_stats(days: list[dict]) -> list[dict]:
    players = {name: defaultdict(int) for name in _players_in(days)}
    game_types = sorted({game["type"] for day in days for game in day["games"]}, key=str.casefold)
    for stat in players.values():
        for game_type in game_types:
            stat[f"type:{game_type}:sets_for"] = 0
            stat[f"type:{game_type}:sets_against"] = 0
            stat[f"type:{game_type}:series_wins"] = 0
            stat[f"type:{game_type}:series_losses"] = 0

    for day in days:
        t1, t2 = day["teams"]["team1"], day["teams"]["team2"]
        s1, s2 = day["score"]["team1"], day["score"]["team2"]
        outcome = 1 if s1 > s2 else -1 if s1 < s2 else 0
        for team, score_for, score_against in ((t1, s1, s2), (t2, s2, s1)):
            for name in team:
                stat = players[name]
                stat["days_played"] += 1
                stat["games_for"] += score_for
                stat["games_against"] += score_against
                if outcome == 1 and team is t1 or outcome == -1 and team is t2:
                    stat["day_wins"] += 1
                elif outcome == -1 and team is t1 or outcome == 1 and team is t2:
                    stat["day_losses"] += 1
                elif outcome == 0:
                    stat["day_ties"] += 1

        for game in day["games"]:
            for team, sets_for, sets_against, won in (
                (t1, game["team1_sets"], game["team2_sets"], game["winner"] == 1),
                (t2, game["team2_sets"], game["team1_sets"], game["winner"] == 2),
            ):
                for name in team:
                    stat = players[name]
                    stat[f"type:{game['type']}:sets_for"] += sets_for
                    stat[f"type:{game['type']}:sets_against"] += sets_against
                    if game["winner"]:
                        stat[f"type:{game['type']}:series_{'wins' if won else 'losses'}"] += 1

        for award, award_key in (("mvp", "mvp_awards"), ("clown", "clown_awards")):
            name = day["awards"][award]
            if name in players:
                players[name][award_key] += 1

    rows = []
    for name, stat in players.items():
        row = {
            "name": name,
            "days_played": stat["days_played"],
            "days_wins": stat["day_wins"],
            "days_losses": stat["day_losses"],
            "days_ties": stat["day_ties"],
            "days_record": _record(stat["day_wins"], stat["day_losses"], stat["day_ties"]),
            "days_pct": _pct(stat["day_wins"], stat["day_losses"], stat["day_ties"]),
            "games_for": stat["games_for"],
            "games_against": stat["games_against"],
            "games_record": _record(stat["games_for"], stat["games_against"]),
            "games_pct": _pct(stat["games_for"], stat["games_against"]),
            "mvp": stat["mvp_awards"],
            "clown": stat["clown_awards"],
        }
        for game_type in game_types:
            sets_for = stat[f"type:{game_type}:sets_for"]
            sets_against = stat[f"type:{game_type}:sets_against"]
            series_wins = stat[f"type:{game_type}:series_wins"]
            series_losses = stat[f"type:{game_type}:series_losses"]
            key = _key(game_type)
            row[f"{key}_record"] = _record(sets_for, sets_against)
            row[f"{key}_pct"] = _pct(sets_for, sets_against)
            row[f"{key}_series_record"] = _record(series_wins, series_losses)
            row[f"{key}_series_pct"] = _pct(series_wins, series_losses)
        rows.append(row)
    return sorted(rows, key=lambda row: row["name"].casefold())


def _key(game_type: str) -> str:
    return "".join(char.lower() for char in game_type if char.isalnum())


def game_type_stats(days: list[dict]) -> list[dict]:
    stats = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))
    for day in days:
        t1, t2 = day["teams"]["team1"], day["teams"]["team2"]
        for game in day["games"]:
            for team, own, opposing, winner in (
                (t1, game["team1_sets"], game["team2_sets"], game["winner"] == 1),
                (t2, game["team2_sets"], game["team1_sets"], game["winner"] == 2),
            ):
                for name in team:
                    row = stats[game["type"]][name]
                    row["series_played"] += 1
                    row["sets_for"] += own
                    row["sets_against"] += opposing
                    if game["winner"]:
                        row["series_wins" if winner else "series_losses"] += 1

    output = []
    for game_type in sorted(stats, key=str.casefold):
        rows = []
        for name, stat in stats[game_type].items():
            total = stat["sets_for"] + stat["sets_against"]
            series_total = stat["series_wins"] + stat["series_losses"]
            rows.append({
                "name": name,
                "series_played": stat["series_played"],
                "series_record": _record(stat["series_wins"], stat["series_losses"]),
                "series_pct": round(stat["series_wins"] / series_total, 4) if series_total else None,
                "sets_record": _record(stat["sets_for"], stat["sets_against"]),
                "sets_pct": round(stat["sets_for"] / total, 4) if total else None,
            })
        rows.sort(key=lambda row: (-(row["series_pct"] or 0), -row["series_played"], row["name"].casefold()))
        output.append({"type": game_type, "players": rows})
    return output


def chemistry_stats(days: list[dict]) -> list[dict]:
    pairs = defaultdict(lambda: defaultdict(int))
    for day in days:
        score1, score2 = day["score"]["team1"], day["score"]["team2"]
        outcome = 1 if score1 > score2 else -1 if score1 < score2 else 0
        for team, team_outcome in ((day["teams"]["team1"], outcome), (day["teams"]["team2"], -outcome)):
            for first, second in combinations(sorted(team, key=str.casefold), 2):
                row = pairs[(first, second)]
                row["days_together"] += 1
                row["wins"] += team_outcome == 1
                row["losses"] += team_outcome == -1
                row["ties"] += team_outcome == 0
        for team in (day["teams"]["team1"], day["teams"]["team2"]):
            # Self records provide a clean denominator for normalized teammate frequency.
            for name in team:
                pairs[(name, name)]["days_played"] += 1

    rows = []
    for (first, second), stat in pairs.items():
        if first == second:
            continue
        rows.append({
            "player1": first,
            "player2": second,
            "days_together": stat["days_together"],
            "wins": stat["wins"],
            "losses": stat["losses"],
            "ties": stat["ties"],
            "record": _record(stat["wins"], stat["losses"], stat["ties"]),
            "win_pct": _pct(stat["wins"], stat["losses"], stat["ties"]),
            "share_player1_days": round(stat["days_together"] / pairs[(first, first)]["days_played"], 4),
            "share_player2_days": round(stat["days_together"] / pairs[(second, second)]["days_played"], 4),
        })
    return sorted(rows, key=lambda row: (-row["days_together"], row["player1"].casefold(), row["player2"].casefold()))


def elo_rankings(days: list[dict], *, k_factor: int = DEFAULT_K) -> list[dict]:
    """Roster-adjusted Elo: 1500 start, K=24, field-day outcome only."""
    ratings: dict[str, float] = {}
    history: dict[str, list[dict]] = defaultdict(list)
    chronological = sorted(days, key=lambda day: (day["date"], day["excel_row"]))
    for day_number, day in enumerate(chronological, 1):
        team1, team2 = day["teams"]["team1"], day["teams"]["team2"]
        for name in team1 + team2:
            ratings.setdefault(name, float(INITIAL_ELO))
        rating1 = sum(ratings[name] for name in team1) / len(team1)
        rating2 = sum(ratings[name] for name in team2) / len(team2)
        expected1 = 1 / (1 + 10 ** ((rating2 - rating1) / 400))
        score1, score2 = day["score"]["team1"], day["score"]["team2"]
        actual1 = 1 if score1 > score2 else 0 if score1 < score2 else 0.5
        change = k_factor * (actual1 - expected1)
        for name in team1:
            ratings[name] += change / (len(team1) ** 0.5)
        for name in team2:
            ratings[name] -= change / (len(team2) ** 0.5)
        for name in team1 + team2:
            history[name].append({"day_id": day["id"], "date": day["date"], "rating": round(ratings[name], 1)})

    rows = []
    for name, rating in ratings.items():
        rows.append({"name": name, "rating": round(rating, 1), "days_played": len(history[name]), "history": history[name]})
    rows.sort(key=lambda row: (-row["rating"], row["name"].casefold()))
    for rank, row in enumerate(rows, 1):
        row["rank"] = rank
    return rows


def awards_stats(days: list[dict]) -> dict:
    totals = {"mvp": defaultdict(int), "clown": defaultdict(int)}
    for day in days:
        for kind in ("mvp", "clown"):
            name = day["awards"][kind]
            if name:
                totals[kind][name] += 1
    return {
        kind: [
            {"name": name, "awards": count, "days": len(days), "rate": round(count / len(days), 4) if days else 0}
            for name, count in sorted(counts.items(), key=lambda item: (-item[1], item[0].casefold()))
        ]
        for kind, counts in totals.items()
    }


def dashboard_data(days: list[dict], warnings: list[dict], *, source_name: str = "Field_Days.xlsx") -> dict:
    years = sorted({day["year"] for day in days})
    scopes = {"all": days}
    scopes.update({str(year): [day for day in days if day["year"] == year] for year in years})
    stats_by_scope = {scope: player_stats(rows) for scope, rows in scopes.items()}
    elo_by_scope = {scope: elo_rankings(rows) for scope, rows in scopes.items()}
    game_stats_by_scope = {scope: game_type_stats(rows) for scope, rows in scopes.items()}
    chemistry_by_scope = {scope: chemistry_stats(rows) for scope, rows in scopes.items()}
    awards_by_scope = {scope: awards_stats(rows) for scope, rows in scopes.items()}
    return {
        "metadata": {
            "source": source_name,
            "source_sheet": "Days",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "years": years,
            "players": _players_in(days),
            "game_types": sorted({game["type"] for day in days for game in day["games"]}, key=str.casefold),
            "day_count": len(days),
            "elo": {"initial_rating": INITIAL_ELO, "k_factor": DEFAULT_K, "team_size_adjustment": "K change divided by square root of roster size"},
        },
        "summary": {
            "days": len(days),
            "players": len(_players_in(days)),
            "years": len(years),
            "mvp_awards": sum(bool(day["awards"]["mvp"]) for day in days),
            "clown_awards": sum(bool(day["awards"]["clown"]) for day in days),
        },
        "days": sorted(days, key=lambda day: (day["date"], day["excel_row"]), reverse=True),
        "warnings": warnings,
        "stats": stats_by_scope,
        "rankings": elo_by_scope,
        "game_types": game_stats_by_scope,
        "chemistry": chemistry_by_scope,
        "awards": awards_by_scope,
    }
