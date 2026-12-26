from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from itertools import combinations


DEFAULT_K = 100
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
            stat[f"type:{game_type}:score_for"] = 0
            stat[f"type:{game_type}:score_against"] = 0
            stat[f"type:{game_type}:matchup_wins"] = 0
            stat[f"type:{game_type}:matchup_losses"] = 0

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
            for team, score_for, score_against, won in (
                (t1, game["team1_score"], game["team2_score"], game["winner"] == 1),
                (t2, game["team2_score"], game["team1_score"], game["winner"] == 2),
            ):
                for name in team:
                    stat = players[name]
                    stat[f"type:{game['type']}:score_for"] += score_for
                    stat[f"type:{game['type']}:score_against"] += score_against
                    if game["winner"]:
                        stat[f"type:{game['type']}:matchup_{'wins' if won else 'losses'}"] += 1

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
            score_for = stat[f"type:{game_type}:score_for"]
            score_against = stat[f"type:{game_type}:score_against"]
            matchup_wins = stat[f"type:{game_type}:matchup_wins"]
            matchup_losses = stat[f"type:{game_type}:matchup_losses"]
            key = _key(game_type)
            row[f"{key}_record"] = _record(score_for, score_against)
            row[f"{key}_pct"] = _pct(score_for, score_against)
            row[f"{key}_matchup_record"] = _record(matchup_wins, matchup_losses)
            row[f"{key}_matchup_pct"] = _pct(matchup_wins, matchup_losses)
        rows.append(row)
    return sorted(rows, key=lambda row: row["name"].casefold())


def _key(game_type: str) -> str:
    return "".join(char.lower() for char in game_type if char.isalnum())


def _elo_performance_rating(rating: float, stat: dict, average_opponent: float) -> float:
    """Apply the shared performance blend used for current and historical Elo."""
    days_played = stat["days_played"]
    games_played = stat["game_wins"] + stat["game_losses"]
    day_pct = (stat["day_wins"] + 2.5) / (days_played + 5)
    game_pct = (stat["game_wins"] + 5) / (games_played + 10)
    mvp_rate = stat["mvp"] / days_played
    clown_rate = stat["clown"] / days_played
    confidence = min(days_played / 10, 1)
    expected_game_pct = 1 / (1 + 10 ** ((average_opponent - rating) / 400))
    adjustment = (day_pct - 0.5) * 200
    adjustment += (game_pct - expected_game_pct) * 160
    adjustment += (mvp_rate - clown_rate) * 100
    return rating + confidence * adjustment * 3.0


def game_type_stats(days: list[dict]) -> list[dict]:
    stats = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))
    for day in days:
        t1, t2 = day["teams"]["team1"], day["teams"]["team2"]
        for game in day["games"]:
            for team, own, opposing, winner in (
                (t1, game["team1_score"], game["team2_score"], game["winner"] == 1),
                (t2, game["team2_score"], game["team1_score"], game["winner"] == 2),
            ):
                for name in team:
                    row = stats[game["type"]][name]
                    row["matchups"] += 1
                    row["score_for"] += own
                    row["score_against"] += opposing
                    if game["winner"]:
                        row["matchup_wins" if winner else "matchup_losses"] += 1

    output = []
    for game_type in sorted(stats, key=str.casefold):
        rows = []
        for name, stat in stats[game_type].items():
            total = stat["score_for"] + stat["score_against"]
            matchup_total = stat["matchup_wins"] + stat["matchup_losses"]
            rows.append({
                "name": name,
                "games": total,
                "overall_record": _record(stat["score_for"], stat["score_against"]),
                "win_pct": round(stat["score_for"] / total, 4) if total else None,
                "matchups": stat["matchups"],
                "matchup_record": _record(stat["matchup_wins"], stat["matchup_losses"]),
                "matchup_pct": round(stat["matchup_wins"] / matchup_total, 4) if matchup_total else None,
                "score_record": _record(stat["score_for"], stat["score_against"]),
                "score_pct": round(stat["score_for"] / total, 4) if total else None,
            })
        rows.sort(key=lambda row: (-(row["matchup_pct"] or 0), -row["matchups"], row["name"].casefold()))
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
    """Restore the existing Field Days opponent-adjusted Elo and performance blend."""
    rows, _ = _elo_calculations(days, k_factor=k_factor)
    return rows


def _elo_calculations(days: list[dict], *, k_factor: int = DEFAULT_K) -> tuple[list[dict], dict]:
    """Return production rankings and complete chronological rating snapshots."""
    ratings: dict[str, float] = {}
    player_stats: dict[str, dict] = {}
    opponents: dict[str, list[float]] = defaultdict(list)
    history: dict[str, list[dict]] = defaultdict(list)
    chronological = sorted(days, key=lambda day: (day["date"], day["excel_row"]))
    all_players = _players_in(days)
    for name in all_players:
        ratings[name] = float(INITIAL_ELO)
        player_stats[name] = {
            "days_played": 0, "day_wins": 0, "day_losses": 0,
            "game_wins": 0, "game_losses": 0, "mvp": 0, "clown": 0,
        }

    daily_snapshots = []
    player_histories: dict[str, list[dict]] = {name: [] for name in all_players}
    for day_number, day in enumerate(chronological, 1):
        team1, team2 = day["teams"]["team1"], day["teams"]["team2"]
        # This must be captured before applying any result, award, or statistic from today.
        pre_ratings = ratings.copy()
        pre_appearances = {name: player_stats[name]["days_played"] for name in all_players}
        pre_adjusted = {}
        for name in all_players:
            stat = player_stats[name]
            average_opponent = (
                sum(opponents[name]) / len(opponents[name]) if opponents[name] else INITIAL_ELO
            )
            pre_adjusted[name] = (
                _elo_performance_rating(pre_ratings[name], stat, average_opponent)
                if stat["days_played"] else pre_ratings[name]
            )
        rating1 = sum(pre_ratings[name] for name in team1) / len(team1)
        rating2 = sum(pre_ratings[name] for name in team2) / len(team2)
        for name in team1 + team2:
            player_stats[name]["days_played"] += 1
        for name in team1:
            opponents[name].append(rating2)
        for name in team2:
            opponents[name].append(rating1)
        expected1 = 1 / (1 + 10 ** ((rating2 - rating1) / 400))
        score1, score2 = day["score"]["team1"], day["score"]["team2"]
        actual1 = 1 if score1 > score2 else 0 if score1 < score2 else 0.5
        change = k_factor * (actual1 - expected1)
        for name in team1:
            ratings[name] += change / (len(team1) ** 0.5)
        for name in team2:
            ratings[name] -= change / (len(team2) ** 0.5)
        if score1 != score2:
            for name in team1:
                player_stats[name]["day_wins" if score1 > score2 else "day_losses"] += 1
            for name in team2:
                player_stats[name]["day_wins" if score2 > score1 else "day_losses"] += 1

        for game in day["games"]:
            score1, score2 = game["team1_score"], game["team2_score"]
            for name in team1:
                player_stats[name]["game_wins"] += max(score1 - score2, 0)
                player_stats[name]["game_losses"] += max(score2 - score1, 0)
            for name in team2:
                player_stats[name]["game_wins"] += max(score2 - score1, 0)
                player_stats[name]["game_losses"] += max(score1 - score2, 0)

        for award, field in (("mvp", "mvp"), ("clown", "clown")):
            name = day["awards"][award]
            if name in player_stats:
                player_stats[name][field] += 1

        for name in team1 + team2:
            stat = player_stats[name]
            average_opponent = sum(opponents[name]) / len(opponents[name]) if opponents[name] else INITIAL_ELO
            history_rating = _elo_performance_rating(ratings[name], stat, average_opponent)
            history[name].append({"day": day_number, "day_id": day["id"], "date": day["date"], "rating": round(history_rating)})

        score1, score2 = day["score"]["team1"], day["score"]["team2"]
        actual_outcome = 1 if score1 > score2 else 0 if score1 < score2 else 0.5
        day_players = []
        for name in all_players:
            stat = player_stats[name]
            average_opponent = sum(opponents[name]) / len(opponents[name]) if opponents[name] else INITIAL_ELO
            post_adjusted = (
                _elo_performance_rating(ratings[name], stat, average_opponent)
                if stat["days_played"] else ratings[name]
            )
            player_snapshot = {
                "name": name,
                "participated": name in team1 or name in team2,
                "pre_rating": pre_ratings[name],
                "post_rating": ratings[name],
                "pre_performance_adjusted_rating": pre_adjusted[name],
                "post_performance_adjusted_rating": post_adjusted,
                "appearances_before": pre_appearances[name],
                "appearances_after": stat["days_played"],
            }
            day_players.append(player_snapshot)
            player_histories[name].append({
                "day_id": day["id"],
                "date": day["date"],
                **{key: value for key, value in player_snapshot.items() if key != "name"},
            })

        daily_snapshots.append({
            "day_number": day_number,
            "day_id": day["id"],
            "date": day["date"],
            "team1_average_pre_rating": rating1,
            "team2_average_pre_rating": rating2,
            "rating_difference": rating1 - rating2,
            "predicted_team1_win_probability": expected1,
            "actual_outcome": "team1" if actual_outcome == 1 else "team2" if actual_outcome == 0 else "tie",
            "actual_team1_score": score1,
            "actual_team2_score": score2,
            "actual_team1_outcome_value": actual_outcome,
            "teams": {"team1": team1, "team2": team2},
            "players": day_players,
        })

    rows = []
    for name, stat in player_stats.items():
        days_played = stat["days_played"]
        games_played = stat["game_wins"] + stat["game_losses"]
        day_pct = (stat["day_wins"] + 2.5) / (days_played + 5)
        game_pct = (stat["game_wins"] + 5) / (games_played + 10)
        mvp_rate = stat["mvp"] / days_played if days_played else 0
        clown_rate = stat["clown"] / days_played if days_played else 0
        average_opponent = sum(opponents[name]) / len(opponents[name]) if opponents[name] else INITIAL_ELO
        rating = _elo_performance_rating(ratings[name], stat, average_opponent)
        rows.append({
            "name": name,
            "score": round(rating),
            "rating": round(rating),
            "average_opponent_rating": round(average_opponent),
            "day_record": _record(stat["day_wins"], stat["day_losses"]),
            "day_pct": round(day_pct * 100, 1),
            "game_pct": round(game_pct * 100, 1),
            "mvp_rate": round(mvp_rate * 100, 1),
            "clown_rate": round(clown_rate * 100, 1),
            "mvp": stat["mvp"],
            "clown": stat["clown"],
            "days": days_played,
            "days_played": days_played,
            "history": history[name],
        })
    rows.sort(key=lambda row: (-row["score"], row["name"].lower()))
    for rank, row in enumerate(rows, 1):
        row["rank"] = rank
    elo_history = {
        "formula": {
            "prediction": "1 / (1 + 10 ** ((team2_average_pre_rating - team1_average_pre_rating) / scale))",
            "rating_update": "K * (actual_team1_outcome - predicted_team1_win_probability), divided by sqrt(roster size)",
            "performance_adjustment": "_elo_performance_rating(raw_rating, cumulative_statistics, average_opponent_rating)",
            "initial_rating": INITIAL_ELO,
            "k_factor": k_factor,
            "probability_scale": 400,
            "prediction_rating_basis": "raw_elo",
        },
        "days": daily_snapshots,
        "players": player_histories,
    }
    return rows, elo_history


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
    _, elo_history = _elo_calculations(days)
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
        "elo_history": elo_history,
        "game_types": game_stats_by_scope,
        "chemistry": chemistry_by_scope,
        "awards": awards_by_scope,
    }
