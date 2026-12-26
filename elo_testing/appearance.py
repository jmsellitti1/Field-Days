from __future__ import annotations

from statistics import median


MIN_GROUP_SIZE = 3
DEVELOPING_APPEARANCES = 10


def _correlation(pairs: list[tuple[float, float]]) -> float | None:
    if len(pairs) < 3:
        return None
    xs, ys = zip(*pairs)
    mean_x, mean_y = sum(xs) / len(xs), sum(ys) / len(ys)
    covariance = sum((x - mean_x) * (y - mean_y) for x, y in pairs)
    spread_x = sum((x - mean_x) ** 2 for x in xs)
    spread_y = sum((y - mean_y) ** 2 for y in ys)
    if not spread_x or not spread_y:
        return None
    return round(covariance / (spread_x * spread_y) ** 0.5, 4)


def analyze_appearances(days: list[dict], rankings: list[dict]) -> dict:
    """Compare all ranked players by career appearances; no player is excluded."""
    appearance = {row["name"]: row["days_played"] for row in rankings}
    ranking = {row["name"]: row for row in rankings}
    records = {name: {"day_wins": 0, "day_ties": 0, "day_count": 0,
                      "game_wins": 0, "game_ties": 0, "game_count": 0,
                      "mvp": 0, "clown": 0}
               for name in appearance}
    for day in sorted(days, key=lambda row: (row["date"], row["excel_row"])):
        score1, score2 = day["score"]["team1"], day["score"]["team2"]
        for side, roster in (("team1", day["teams"]["team1"]), ("team2", day["teams"]["team2"])):
            won = score1 > score2 if side == "team1" else score2 > score1
            tied = score1 == score2
            for name in roster:
                stat = records[name]
                stat["day_count"] += 1
                stat["day_wins"] += int(won)
                stat["day_ties"] += int(tied)
        for game in day["games"]:
            for side, roster in (("team1", day["teams"]["team1"]), ("team2", day["teams"]["team2"])):
                won = game["winner"] == (1 if side == "team1" else 2)
                tied = game["winner"] == 0
                for name in roster:
                    stat = records[name]
                    stat["game_count"] += 1
                    stat["game_wins"] += int(won)
                    stat["game_ties"] += int(tied)
        for award in ("mvp", "clown"):
            name = day["awards"][award]
            if name in records:
                records[name][award] += 1

    player_rows = []
    for name, count in appearance.items():
        stat = records[name]
        day_pct = (stat["day_wins"] + 0.5 * stat["day_ties"]) / stat["day_count"] if stat["day_count"] else None
        game_pct = (stat["game_wins"] + 0.5 * stat["game_ties"]) / stat["game_count"] if stat["game_count"] else None
        player_rows.append({
            "name": name,
            "group": "developing" if count < DEVELOPING_APPEARANCES else "established",
            "appearances": count,
            "elo": ranking[name]["score"],
            "day_win_pct": day_pct,
            "individual_game_win_pct": game_pct,
            "mvp_per_appearance": stat["mvp"] / count if count else 0,
            "clown_per_appearance": stat["clown"] / count if count else 0,
        })

    groups = {}
    insufficient = []
    for label in ("developing", "established"):
        rows = [row for row in player_rows if row["group"] == label]
        if len(rows) < MIN_GROUP_SIZE:
            insufficient.append(f"{label}: {len(rows)} player(s); at least {MIN_GROUP_SIZE} recommended")
        groups[label] = {
            "player_count": len(rows),
            "mean_elo": sum(row["elo"] for row in rows) / len(rows) if rows else None,
            "median_elo": median(row["elo"] for row in rows) if rows else None,
            "mean_day_win_pct": _mean(row["day_win_pct"] for row in rows),
            "mean_individual_game_win_pct": _mean(row["individual_game_win_pct"] for row in rows),
            "mean_mvp_per_appearance": _mean(row["mvp_per_appearance"] for row in rows),
            "mean_clown_per_appearance": _mean(row["clown_per_appearance"] for row in rows),
        }

    correlation_fields = (
        "appearances", "day_win_pct", "individual_game_win_pct",
        "mvp_per_appearance", "clown_per_appearance",
    )
    correlations = {}
    for field in correlation_fields:
        pairs = [(row["elo"], row[field]) for row in player_rows if row[field] is not None]
        correlations[field] = _correlation(pairs)
        if correlations[field] is None:
            insufficient.append(f"ELO correlation for {field}: fewer than 3 usable players or no variation")
    return {
        "threshold_appearances": DEVELOPING_APPEARANCES,
        "minimum_group_size": MIN_GROUP_SIZE,
        "groups": groups,
        "elo_correlations": correlations,
        "insufficient_sample_flags": insufficient,
        "players": sorted(player_rows, key=lambda row: row["name"].casefold()),
    }


def _mean(values) -> float | None:
    values = [value for value in values if value is not None]
    return sum(values) / len(values) if values else None
